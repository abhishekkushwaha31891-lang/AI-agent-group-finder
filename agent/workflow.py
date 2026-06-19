import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from agent.config import Settings

logger = logging.getLogger(__name__)


class WorkflowOrchestrator:
    def __init__(self, settings: Settings, group_finder, content_collector, posting_engine, reporter):
        self.settings = settings
        self.group_finder = group_finder
        self.content_collector = content_collector
        self.posting_engine = posting_engine
        self.reporter = reporter
        self.scheduler = AsyncIOScheduler(timezone=settings.TIMEZONE)

    def _schedule_jobs(self):
        self.scheduler.add_job(self.group_finder.discover_groups, "interval", minutes=self.settings.DISCOVERY_INTERVAL_MINUTES)
        self.scheduler.add_job(self.content_collector.scan_sources, "interval", minutes=self.settings.CONTENT_SCAN_INTERVAL_MINUTES)
        self.scheduler.add_job(self.posting_engine.process_queue, "interval", seconds=self.settings.POSTING_FREQUENCY_SECONDS)
        self.scheduler.add_job(self.reporter.generate_daily_report, "cron", hour=self.settings.DAILY_REPORT_HOUR, minute=self.settings.DAILY_REPORT_MINUTE)

    async def start(self):
        logger.info("Starting workflow orchestrator...")
        self._schedule_jobs()
        await self._run_startup_tasks()
        self.scheduler.start()
        logger.info("Workflow orchestrator started.")

    async def _run_startup_tasks(self):
        await self.content_collector.scan_sources()
        await self.group_finder.discover_groups()
        await self.posting_engine.process_queue()
