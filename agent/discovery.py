import datetime
import logging
import random
from typing import List

from sqlalchemy.sql import or_, select

from agent.config import Settings
from agent.db import TelegramGroup, get_session, safe_commit
from agent.telegram_client import TelegramAccountManager

logger = logging.getLogger(__name__)


class GroupFinder:
    BASE_KEYWORDS = [
        "jobs",
        "hiring",
        "fresher jobs",
        "remote jobs",
        "work from home",
        "software jobs",
        "developer jobs",
        "IT jobs",
        "AI jobs",
        "internship",
        "placement",
        "startup hiring",
        "walk-in interview",
        "urgent hiring",
        "career opportunities",
    ]

    VARIATIONS = [
        "India",
        "2026",
        "urgent",
        "freshers",
        "remote",
        "work from home",
        "hiring",
        "weekly",
        "internship",
    ]

    LANG_KEYWORDS = ["English", "Hindi", "Bengali", "Tamil", "Telugu", "Kannada"]

    def __init__(self, manager: TelegramAccountManager, SessionLocal, settings: Settings):
        self.manager = manager
        self.SessionLocal = SessionLocal
        self.settings = settings

    def _generate_keyword_variations(self) -> List[str]:
        variations = set(self.BASE_KEYWORDS)
        for base in self.BASE_KEYWORDS:
            for suffix in random.sample(self.VARIATIONS, min(4, len(self.VARIATIONS))):
                variations.add(f"{base} {suffix}")
                variations.add(f"{suffix} {base}")
        return list(variations)

    def _is_spam_group(self, chat) -> bool:
        title = getattr(chat, "title", "") or ""
        summary = getattr(chat, "about", "") or ""
        spam_terms = ["spam", "earn", "free", "lottery", "click here", "giveaway", "crypto"]
        return any(term in title.lower() or term in summary.lower() for term in spam_terms)

    def _language_relevant(self, chat) -> str:
        title = getattr(chat, "title", "") or ""
        for lang in self.LANG_KEYWORDS:
            if lang.lower() in title.lower():
                return lang
        return "English"

    def _already_processed(self, session, group_id: str, username: str = None) -> bool:
        filters = [TelegramGroup.group_id == group_id]
        if username:
            filters.append(TelegramGroup.username == username)
        statement = select(TelegramGroup).where(or_(*filters))
        return session.execute(statement).scalar_one_or_none() is not None

    async def _has_recent_activity(self, entity) -> bool:
        client = await self.manager.get_client(await self.manager.get_preferred_account())
        try:
            cutoff = datetime.datetime.utcnow() - datetime.timedelta(days=7)
            recent = 0
            async for message in client.iter_messages(entity, limit=20):
                if message.date and message.date.replace(tzinfo=None) >= cutoff:
                    recent += 1
                    if recent >= 3:
                        return True
        except Exception:
            return False
        return False

    async def discover_groups(self):
        keywords = self._generate_keyword_variations()
        session = get_session(self.SessionLocal)
        try:
            for keyword in keywords:
                logger.info("Searching groups for keyword: %s", keyword)
                chats = await self.manager.scan_public_groups(keyword)
                for chat in chats:
                    entity_id = str(getattr(chat, "id", None))
                    username = getattr(chat, "username", None)
                    if not entity_id or self._already_processed(session, entity_id, username):
                        continue
                    if self._is_spam_group(chat):
                        continue
                    info = await self.manager.get_group_stats(chat)
                    if info["member_count"] is None or info["member_count"] < 50:
                        continue
                    if info["member_count"] > 50000:
                        continue
                    if not await self._has_recent_activity(chat):
                        continue
                    can_post = await self.manager.can_post(chat)
                    joined_entity = None
                    if can_post:
                        joined_entity = await self.manager.join_group(chat)
                    group = TelegramGroup(
                        group_id=entity_id,
                        title=info["title"],
                        username=info["username"],
                        invite_link=info["invite_link"],
                        member_count=info["member_count"],
                        posting_permission=can_post,
                        last_activity=datetime.datetime.utcnow(),
                        language=self._language_relevant(chat),
                        source_keyword=keyword,
                        join_date=datetime.datetime.utcnow() if joined_entity else None,
                    )
                    session.add(group)
                    safe_commit(session)
                    logger.info("Discovered group: %s (%s) - joined=%s", group.title, keyword, bool(joined_entity))
        finally:
            session.close()
