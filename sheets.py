import logging
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
from config import SPREADSHEET_ID, CREDENTIALS_FILE

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

HEADERS = ["📅 Дата", "👤 Имя", "📱 Телефон", "🆔 Telegram ID", "📛 Username"]


def get_sheet():
    """Подключение к Google Sheets."""
    creds = Credentials.from_service_account_file(CREDENTIALS_FILE, scopes=SCOPES)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(SPREADSHEET_ID)
    return spreadsheet.sheet1


def ensure_headers(sheet: gspread.Worksheet):
    """Добавляет заголовки если таблица пустая."""
    existing = sheet.row_values(1)
    if not existing:
        sheet.append_row(HEADERS)
        # Форматируем заголовки жирным
        sheet.format("A1:E1", {
            "textFormat": {"bold": True},
            "backgroundColor": {"red": 0.2, "green": 0.6, "blue": 1.0}
        })


def append_client(name: str, phone: str, user_id: int, username: str) -> bool:
    """
    Добавляет строку с данными клиента в таблицу.
    Возвращает True при успехе, False при ошибке.
    """
    try:
        sheet = get_sheet()
        ensure_headers(sheet)
        now = datetime.now().strftime("%d.%m.%Y %H:%M")
        row = [now, name, phone, str(user_id), username]
        sheet.append_row(row)
        logger.info(f"Записано в Sheets: {name} | {phone} | {user_id}")
        return True
    except gspread.exceptions.SpreadsheetNotFound:
        logger.error("❌ Таблица не найдена — проверьте SPREADSHEET_ID в config.py")
        return False
    except gspread.exceptions.APIError as e:
        logger.error(f"❌ Google API ошибка {e.response.status_code}: {e.response.json()}")
        return False
    except Exception as e:
        logger.error(f"❌ Неизвестная ошибка Google Sheets: {type(e).__name__}: {e}")
        return False