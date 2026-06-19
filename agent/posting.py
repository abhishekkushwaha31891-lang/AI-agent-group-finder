import asyncio
import datetime
import logging
import random
from typing import Optional

from sqlalchemy import select

from agent.config import Settings
from agent.content import AIContentGenerator
from agent.db import ContentItem, PostLog, TelegramGroup, get_session, safe_commit
from agent.logging import GoogleSheetsLogger
from agent.telegram_client import TelegramAccountManager

logger = logging.getLogger(__name__)


class AutoPostingEngine:
    def __init__(self, manager: TelegramAccountManager, SessionLocal, settings: Settings, sheet_logger: GoogleSheetsLogger | None = None):
        self.manager = manager
        self.SessionLocal = SessionLocal
        self.settings = settings
        self.generator = AIContentGenerator(settings)
        self.sheet_logger = sheet_logger

    async def process_queue(self):
        session = get_session(self.SessionLocal)
        try:
            statement = select(ContentItem).where(ContentItem.processed == False)
            content_items = session.execute(statement).scalars().all()
            if not content_items:
                logger.info("No new content items to post.")
                return

            group_statement = select(TelegramGroup).where(TelegramGroup.posting_permission == True)
            groups = session.execute(group_statement).scalars().all()
            if not groups:
                logger.info("No eligible groups configured for posting.")
                return

            for content_item in content_items:
                message = self.generator.generate_message(content_item)
                for group in groups:
                    already_posted = any(log.content_id == content_item.id for log in group.posted)
                    if already_posted:
                        continue
                    await self._send_message_to_group(session, content_item, group, message)
                content_item.processed = True
                safe_commit(session)
        finally:
            session.close()

    async def _send_message_to_group(self, session, content_item: ContentItem, group: TelegramGroup, message: str):
        account = await self.manager.get_preferred_account()
        try:
            entity = group.username or group.group_id
            if content_item.media_path:
                result = await self.manager.send_media(entity, content_item.media_path, caption=message)
            else:
                result = await self.manager.send_message(entity, message)
            log = PostLog(
                telegram_account=account.phone,
                group_id=group.id,
                content_id=content_item.id,
                content_title=content_item.title,
                content_type=content_item.content_type,
                status="success",
                message_id=str(getattr(result, "id", "")),
                error_message=None,
            )
            session.add(log)
            safe_commit(session)
            logger.info("Posted content '%s' to group %s", content_item.title, group.title)
            if self.sheet_logger:
                self.sheet_logger.log_post([
                    log.timestamp.strftime("%Y-%m-%d"),
                    log.timestamp.strftime("%H:%M:%S"),
                    log.telegram_account,
                    group.title,
                    group.invite_link or "",
                    log.content_title,
                    log.content_type,
                    log.status,
                    log.message_id,
                    log.error_message or "",
                ])
            await self._sleep_random()
        except Exception as exc:
            log = PostLog(
                telegram_account=account.phone,
                group_id=group.id,
                content_id=content_item.id,
                content_title=content_item.title,
                content_type=content_item.content_type,
                status="failed",
                message_id=None,
                error_message=str(exc),
            )
            session.add(log)
            safe_commit(session)
            logger.error("Failed to post to group %s: %s", group.title, exc)
            if self.sheet_logger:
                self.sheet_logger.log_post([
                    log.timestamp.strftime("%Y-%m-%d"),
                    log.timestamp.strftime("%H:%M:%S"),
                    log.telegram_account,
                    group.title,
                    group.invite_link or "",
                    log.content_title,
                    log.content_type,
                    log.status,
                    "",
                    log.error_message or "",
                ])

    async def _sleep_random(self):
        delay = random.randint(5, 18)
        await asyncio.sleep(delay)
