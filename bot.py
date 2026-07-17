import asyncio

from aiogram import Bot, Dispatcher
from loguru import logger

from config import get_settings
from database.db import close_db, init_db
from handlers.filters import router as filters_router
from handlers.settings import router as settings_router
from handlers.start import router as start_router
from middleware.access import AccessMiddleware
from scheduler.monitor import setup_scheduler


async def main() -> None:
    settings = get_settings()
    await init_db(settings.database_path)

    bot = Bot(token=settings.bot_token)
    dispatcher = Dispatcher()
    dispatcher.message.middleware(AccessMiddleware(settings.allowed_user_ids))
    dispatcher.include_router(start_router)
    dispatcher.include_router(filters_router)
    dispatcher.include_router(settings_router)

    scheduler = setup_scheduler(bot, settings)
    scheduler.start()

    logger.info("Bot started")
    try:
        await dispatcher.start_polling(bot)
    finally:
        scheduler.shutdown(wait=True)
        await asyncio.sleep(0)
        await bot.session.close()
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
