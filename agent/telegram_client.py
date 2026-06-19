import asyncio
import logging
import os
from dataclasses import dataclass
from typing import List, Optional

from telethon import TelegramClient, errors, functions, types  # type: ignore[import]

from agent.config import Settings

logger = logging.getLogger(__name__)


@dataclass
class TelegramAccountInfo:
    phone: str
    session_file: str
    is_backup: bool = False
    banned: bool = False
    client: Optional[TelegramClient] = None


class TelegramAccountManager:
    def __init__(self, settings: Settings):
        self.settings = settings
        os.makedirs(self.settings.TELEGRAM_SESSION_DIR, exist_ok=True)
        self.accounts: List[TelegramAccountInfo] = self._load_accounts()

    def _load_accounts(self) -> List[TelegramAccountInfo]:
        accounts = []
        for phone in self.settings.telegram_accounts:
            normalized = phone.strip()
            if not normalized:
                continue
            session_file = os.path.join(self.settings.TELEGRAM_SESSION_DIR, normalized.replace("+", "p"))
            accounts.append(TelegramAccountInfo(phone=normalized, session_file=session_file))
        return accounts

    async def get_client(self, account: TelegramAccountInfo) -> Optional[TelegramClient]:
        if account.client and account.client.is_connected():
            return account.client

        client = TelegramClient(account.session_file, self.settings.TELEGRAM_API_ID, self.settings.TELEGRAM_API_HASH)
        try:
            await client.connect()
        except Exception as exc:
            logger.warning("Telegram account %s connection failed: %s", account.phone, exc)
            return None

        try:
            if not await client.is_user_authorized():
                logger.warning("Telegram account %s is not authorized. Sign in manually to create a session file.", account.phone)
        except Exception as exc:
            logger.warning("Failed to verify authorization for %s: %s", account.phone, exc)
            await client.disconnect()
            return None

        account.client = client
        return client

    async def get_preferred_account(self) -> TelegramAccountInfo:
        for account in self.accounts:
            if account.banned:
                continue
            return account
        raise RuntimeError("No available Telegram accounts.")

    async def safe_execute(self, func, *args, **kwargs):
        account = await self.get_preferred_account()
        client = await self.get_client(account)
        try:
            return await func(client, account, *args, **kwargs)
        except (errors.FloodWaitError, errors.AuthKeyError, errors.RPCError) as exc:
            logger.warning("Account %s hit an error: %s", account.phone, exc)
            if isinstance(exc, errors.FloodWaitError):
                account.banned = True
            raise

    async def scan_public_groups(self, keyword: str) -> List[types.Chat|types.Channel]:
        account = await self.get_preferred_account()
        client = await self.get_client(account)
        if client is None:
            logger.warning("Skipping group search for keyword %s because Telegram client is unavailable.", keyword)
            return []
        try:
            result = await client(functions.contacts.SearchRequest(q=keyword, limit=50))
            groups = []
            for peer in result.chats:
                if isinstance(peer, (types.Channel, types.Chat)):
                    groups.append(peer)
            return groups
        except Exception as exc:
            logger.error("Error searching groups with keyword %s: %s", keyword, exc)
            return []

    async def join_group(self, entity) -> Optional[types.EntityLike]:
        account = await self.get_preferred_account()
        client = await self.get_client(account)
        if client is None:
            logger.warning("Skipping join_group because Telegram client is unavailable.")
            return None
        try:
            entity = await client.get_entity(entity)
            if hasattr(entity, "username") and entity.username:
                await client(functions.channels.JoinChannelRequest(channel=entity.username))
            else:
                await client(functions.channels.JoinChannelRequest(channel=entity))
            return entity
        except errors.UserAlreadyParticipantError:
            return entity
        except Exception as exc:
            logger.warning("Failed to join group %s: %s", getattr(entity, "title", entity), exc)
            return None

    async def get_group_stats(self, entity):
        account = await self.get_preferred_account()
        client = await self.get_client(account)
        if client is None:
            logger.warning("Skipping get_group_stats because Telegram client is unavailable.")
            return {
                "title": getattr(entity, "title", ""),
                "username": getattr(entity, "username", None),
                "member_count": None,
                "invite_link": getattr(entity, "username", None) and f"https://t.me/{entity.username}" or None,
                "entity": entity,
            }
        entity = await client.get_entity(entity)
        member_count = None
        try:
            if isinstance(entity, types.Channel):
                member_count = entity.participants_count or 0
            else:
                participants = await client.get_participants(entity, limit=1)
                member_count = len(participants)
        except Exception:
            member_count = None
        return {
            "title": getattr(entity, "title", ""),
            "username": getattr(entity, "username", None),
            "member_count": member_count,
            "invite_link": getattr(entity, "username", None) and f"https://t.me/{entity.username}" or None,
            "entity": entity,
        }

    async def can_post(self, entity) -> bool:
        account = await self.get_preferred_account()
        client = await self.get_client(account)
        if client is None:
            return False
        try:
            permissions = await client.get_permissions(entity)
            return bool(getattr(permissions, "send_messages", True))
        except Exception:
            return False

    async def send_message(self, entity, message: str):
        account = await self.get_preferred_account()
        client = await self.get_client(account)
        if client is None:
            raise RuntimeError("Telegram client unavailable")
        return await client.send_message(entity, message)

    async def send_media(self, entity, file_path: str, caption: str = None):
        account = await self.get_preferred_account()
        client = await self.get_client(account)
        if client is None:
            raise RuntimeError("Telegram client unavailable")
        entity = await client.get_entity(entity)
        if file_path.startswith("http://") or file_path.startswith("https://"):
            import urllib.request

            with urllib.request.urlopen(file_path, timeout=30) as response:
                content = response.read()
            return await client.send_file(entity, content, caption=caption)
        return await client.send_file(entity, file_path, caption=caption)
