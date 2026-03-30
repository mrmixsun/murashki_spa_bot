from __future__ import annotations

import asyncio
import logging
import sys
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from marina_bot import config
from marina_bot.database import Database
from marina_bot.handlers import router
from marina_bot.jobs import send_daily_reports
from marina_bot.middlewares import AccessAuthMiddleware, DbTimezoneMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    if not config.BOT_TOKEN:
        logger.error(
            "Задайте переменную окружения BOT_TOKEN (в панели хостинга или в .env локально)"
        )
        sys.exit(1)

    tz = ZoneInfo(config.TZ)
    db = Database(config.DATABASE_PATH)
    await db.init()

    if config.PROXY_URL:
        session = AiohttpSession(proxy=config.PROXY_URL)
        logger.info("Используется прокси для Telegram API (PROXY_URL задан)")
        bot = Bot(token=config.BOT_TOKEN, session=session)
    else:
        bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher()
    dp.update.middleware(DbTimezoneMiddleware(db, tz))
    dp.update.middleware(AccessAuthMiddleware(db))
    dp.include_router(router)

    scheduler = AsyncIOScheduler(timezone=tz)
    scheduler.add_job(
        send_daily_reports,
        CronTrigger(
            hour=config.DAILY_REPORT_HOUR,
            minute=config.DAILY_REPORT_MINUTE,
        ),
        kwargs={"bot": bot, "db": db, "tz": tz},
        id="daily_report",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(
        "Планировщик: ежедневный отчёт в %02d:%02d (%s)",
        config.DAILY_REPORT_HOUR,
        config.DAILY_REPORT_MINUTE,
        config.TZ,
    )

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
