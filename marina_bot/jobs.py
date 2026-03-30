from __future__ import annotations

import datetime as dt
import logging
from zoneinfo import ZoneInfo

from aiogram import Bot

from marina_bot.config import ALLOWED_USER_IDS
from marina_bot.database import Database
from marina_bot.formatting import format_day_report

logger = logging.getLogger(__name__)


async def send_daily_reports(bot: Bot, db: Database, tz: ZoneInfo) -> None:
    if ALLOWED_USER_IDS:
        uids = sorted(ALLOWED_USER_IDS)
    else:
        uids = await db.list_bot_user_telegram_ids()
        if not uids:
            logger.warning(
                "ALLOWED_USER_IDS пуст и в bot_users никого нет — "
                "ежедневный отчёт в 22:00 некому отправить"
            )
            return
    today = dt.datetime.now(tz).date()
    for uid in uids:
        rows, total_rub, total_min = await db.sessions_for_local_date(uid, today, tz)
        text = format_day_report(
            today,
            rows,
            total_rub,
            total_min,
            tz,
            title="Итог дня (авто, 22:00)",
        )
        try:
            await bot.send_message(uid, text)
        except Exception:
            logger.exception("Не удалось отправить отчёт пользователю %s", uid)
