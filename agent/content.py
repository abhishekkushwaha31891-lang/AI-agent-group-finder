import datetime
import logging
from typing import List

import anthropic
import requests
from bs4 import BeautifulSoup
from sqlalchemy import select

from agent.config import Settings
from agent.db import ContentItem, get_session, safe_commit

logger = logging.getLogger(__name__)


class ContentCollector:
    def __init__(self, settings: Settings, SessionLocal):
        self.settings = settings
        self.SessionLocal = SessionLocal
        self.sources = [url.strip() for url in settings.content_source_urls if url.strip()]

    async def scan_sources(self) -> List[ContentItem]:
        items = []
        session = get_session(self.SessionLocal)
        try:
            for source in self.sources:
                try:
                    response = requests.get(source, timeout=20)
                    if response.status_code != 200:
                        continue
                    page = BeautifulSoup(response.text, "html.parser")
                    title = page.title.string.strip() if page.title else source
                    description = page.find("meta", attrs={"name": "description"})
                    summary = description["content"].strip() if description else title
                    content_type = self._guess_content_type(source)
                    media_path = self._extract_media_url(page, source, content_type)
                    exists = session.execute(select(ContentItem).where(ContentItem.url == source)).scalar_one_or_none()
                    if exists:
                        continue
                    item = ContentItem(
                        title=title,
                        url=source,
                        content_type=content_type,
                        media_path=media_path,
                        media_type=content_type if media_path else "text",
                        summary=summary,
                        published_at=datetime.datetime.utcnow(),
                    )
                    session.add(item)
                    safe_commit(session)
                    items.append(item)
                except Exception as exc:
                    logger.warning("Failed to fetch content from %s: %s", source, exc)
            return items
        finally:
            session.close()

    def _guess_content_type(self, source: str) -> str:
        lower = source.lower()
        if lower.endswith((".jpg", ".jpeg", ".png", ".gif")):
            return "image"
        if lower.endswith((".mp4", ".mov", ".avi", ".webm")):
            return "video"
        if lower.endswith((".pdf",)):
            return "document"
        return "article"

    def _extract_media_url(self, page: BeautifulSoup, source: str, content_type: str) -> str | None:
        if content_type in {"image", "video", "document"}:
            return source
        image = page.find("meta", attrs={"property": "og:image"}) or page.find("meta", attrs={"name": "twitter:image"})
        if image and image.get("content"):
            return image.get("content")
        return None


class AIContentGenerator:
    TEMPLATE = """
You are a marketing copywriter for JobMagica AI. Create different post styles from the content below.

Content title: {title}
Content URL: {url}
Summary: {summary}

Produce 6 unique messages:
1. Short post
2. Medium post
3. Long post
4. Promotional message
5. Professional message
6. Community style message

Include a CTA, at least one hashtag, and emojis in a natural way.
"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = anthropic.Anthropic(api_key=settings.CLAUDE_API_KEY)
        self.model = "claude-opus-4-1"

    def generate_variations(self, content_item: ContentItem) -> List[str]:
        prompt = self.TEMPLATE.format(title=content_item.title, url=content_item.url, summary=content_item.summary)
        response = self.client.completions.create(
            model=self.model,
            prompt=f"Human: {prompt}\nAssistant:",
            max_tokens_to_sample=850,
            temperature=0.9,
            stop_sequences=["\nHuman:"],
        )
        text = getattr(response, "completion", "").strip()
        return [variation.strip() for variation in text.split("\n\n") if variation.strip()][:6]

    def generate_message(self, content_item: ContentItem) -> str:
        variations = self.generate_variations(content_item)
        if variations:
            return variations[0]
        return f"New update: {content_item.title} — {content_item.url}"
