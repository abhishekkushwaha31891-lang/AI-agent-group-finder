import datetime
import logging
from pathlib import Path

import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy import func, select

from agent.config import Settings
from agent.db import ContentItem, PostLog, TelegramGroup, get_session

logger = logging.getLogger(__name__)


class DailyReporter:
    def __init__(self, SessionLocal, settings: Settings):
        self.SessionLocal = SessionLocal
        self.settings = settings
        self.report_dir = Path("reports")
        self.report_dir.mkdir(parents=True, exist_ok=True)

    async def generate_daily_report(self):
        session = get_session(self.SessionLocal)
        try:
            today = datetime.date.today()
            start = datetime.datetime.combine(today, datetime.time.min)
            end = datetime.datetime.combine(today, datetime.time.max)
            summary = {
                "new_groups": session.execute(select(func.count()).select_from(TelegramGroup).where(TelegramGroup.join_date >= start)).scalar_one(),
                "posts_published": session.execute(select(func.count()).select_from(PostLog).where(PostLog.timestamp >= start, PostLog.status == "success")).scalar_one(),
                "failed_posts": session.execute(select(func.count()).select_from(PostLog).where(PostLog.timestamp >= start, PostLog.status == "failed")).scalar_one(),
            }
            summary["success_rate"] = self._calculate_success_rate(summary)

            posts = session.execute(select(PostLog).where(PostLog.timestamp >= start)).scalars().all()
            rows = [
                {
                    "Date": log.timestamp.date(),
                    "Time": log.timestamp.time(),
                    "Telegram Account": log.telegram_account,
                    "Group Name": log.group.title if log.group else None,
                    "Group Link": log.group.invite_link if log.group else None,
                    "Content Title": log.content_title,
                    "Content Type": log.content_type,
                    "Post Status": log.status,
                    "Message ID": log.message_id,
                    "Error Message": log.error_message,
                }
                for log in posts
            ]
            df = pd.DataFrame(rows)
            filename_base = self.report_dir / f"daily_report_{today.isoformat()}"
            csv_path = filename_base.with_suffix(".csv")
            excel_path = filename_base.with_suffix(".xlsx")
            pdf_path = filename_base.with_suffix(".pdf")
            df.to_csv(csv_path, index=False)
            df.to_excel(excel_path, index=False)
            self._write_pdf(pdf_path, summary, df)
            logger.info("Daily report generated: %s", csv_path)
        finally:
            session.close()

    def _calculate_success_rate(self, summary):
        success = summary.get("posts_published", 0)
        failed = summary.get("failed_posts", 0)
        total = success + failed
        return f"{(success / total * 100):.1f}%" if total else "0%"

    def _write_pdf(self, path: Path, summary: dict, df: pd.DataFrame):
        c = canvas.Canvas(str(path), pagesize=letter)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(40, 750, "JobMagica Telegram Agent Daily Report")
        c.setFont("Helvetica", 11)
        y = 720
        for key, value in summary.items():
            c.drawString(40, y, f"{key.replace('_', ' ').title()}: {value}")
            y -= 20
        y -= 20
        c.drawString(40, y, "Recent post logs:")
        y -= 24
        for _, row in df.tail(8).iterrows():
            text = f"{row['Time']} | {row['Group Name']} | {row['Content Title']} | {row['Post Status']}"
            c.drawString(40, y, text[:100])
            y -= 16
            if y < 80:
                c.showPage()
                y = 750
        c.save()
