import logging
from pathlib import Path

import gspread
from google.oauth2.service_account import Credentials

from agent.config import Settings

logger = logging.getLogger(__name__)


class GoogleSheetsLogger:
    HEADERS = [
        "Date",
        "Time",
        "Telegram Account",
        "Group Name",
        "Group Link",
        "Content Title",
        "Content Type",
        "Post Status",
        "Message ID",
        "Error Message",
    ]

    def __init__(self, settings: Settings):
        self.settings = settings
        self.enabled = False

        service_account_file = settings.GOOGLE_SERVICE_ACCOUNT_FILE
        if not service_account_file or service_account_file.strip().lower().startswith("http"):
            logger.warning("Invalid Google service account file path '%s'. Google Sheets logging disabled.", service_account_file)
            return

        service_account_path = Path(service_account_file)
        if not service_account_path.is_file():
            logger.warning("Google service account file not found at %s. Google Sheets logging disabled.", service_account_file)
            return

        try:
            self.client = self._authorize(service_account_path)
            self.sheet = self._open_or_create_sheet()
            self.enabled = True
        except Exception as e:
            logger.warning("Failed to initialize Google Sheets logger: %s. Logging disabled.", e)
            self.enabled = False

    def _authorize(self, service_account_path: Path):
        credentials = Credentials.from_service_account_file(str(service_account_path), scopes=[
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive.file",
        ])
        return gspread.authorize(credentials)

    def _open_or_create_sheet(self):
        try:
            spreadsheet = self.client.open(self.settings.GOOGLE_SHEETS_SPREADSHEET_NAME)
        except gspread.SpreadsheetNotFound:
            spreadsheet = self.client.create(self.settings.GOOGLE_SHEETS_SPREADSHEET_NAME)
        sheet = spreadsheet.sheet1
        if sheet.row_count == 0:
            sheet.append_row(self.HEADERS)
        return sheet

    def log_post(self, row: list):
        if not self.enabled:
            return
        try:
            self.sheet.append_row(row)
        except Exception as exc:
            logger.warning("Unable to append row to Google Sheets: %s", exc)
