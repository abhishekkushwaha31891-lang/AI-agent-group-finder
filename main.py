import asyncio
import logging

from agent.config import Settings
from agent.db import create_tables, init_db
from agent.discovery import GroupFinder
from agent.content import ContentCollector
from agent.logging import GoogleSheetsLogger
from agent.posting import AutoPostingEngine
from agent.reports import DailyReporter
from agent.telegram_client import TelegramAccountManager
from agent.workflow import WorkflowOrchestrator

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


async def startup():
    settings = Settings()
    engine, SessionLocal = init_db(settings.DATABASE_URL)
    create_tables(engine)

    account_manager = TelegramAccountManager(settings)
    group_finder = GroupFinder(account_manager, SessionLocal, settings)
    content_collector = ContentCollector(settings, SessionLocal)
    sheet_logger = GoogleSheetsLogger(settings)
    posting_engine = AutoPostingEngine(account_manager, SessionLocal, settings, sheet_logger)
    reporter = DailyReporter(SessionLocal, settings)
    orchestrator = WorkflowOrchestrator(settings, group_finder, content_collector, posting_engine, reporter)

    await orchestrator.start()
    logger.info("Telegram Job Group Discovery Agent is running.")

    try:
        await asyncio.Event().wait()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down agent...")


if __name__ == "__main__":
    asyncio.run(startup())
