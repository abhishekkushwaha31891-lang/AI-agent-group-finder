import os
from typing import List

from dotenv import load_dotenv  # type: ignore[import]
from pydantic import Field
from pydantic_settings import BaseSettings

load_dotenv()


def _parse_list_from_env(value: str) -> List[str]:
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


class Settings(BaseSettings):
    # Claude
    CLAUDE_API_KEY: str

    # Telegram
    TELEGRAM_API_ID: int
    TELEGRAM_API_HASH: str
    TELEGRAM_SESSION_DIR: str = "./sessions"
    TELEGRAM_ACCOUNTS: str = ""

    # Database
    DATABASE_URL: str

    # Google Sheets
    GOOGLE_SERVICE_ACCOUNT_FILE: str
    GOOGLE_SHEETS_SPREADSHEET_NAME: str

    # Content discovery
    CONTENT_SOURCE_URLS: str = ""

    # Scheduler
    POSTING_FREQUENCY_SECONDS: int = 600
    DISCOVERY_INTERVAL_MINUTES: int = 30
    CONTENT_SCAN_INTERVAL_MINUTES: int = 15
    RETRY_FAILED_DELAY_SECONDS: int = 120
    TIMEZONE: str = "UTC"
    DAILY_REPORT_HOUR: int = 23
    DAILY_REPORT_MINUTE: int = 45

    @property
    def telegram_accounts(self) -> List[str]:
        return _parse_list_from_env(self.TELEGRAM_ACCOUNTS)

    @property
    def content_source_urls(self) -> List[str]:
        return _parse_list_from_env(self.CONTENT_SOURCE_URLS)

    class Config:
        env_file = ".env"
        case_sensitive = False


def get_settings() -> Settings:
    return Settings()
