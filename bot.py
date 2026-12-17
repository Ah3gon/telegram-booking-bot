"""Точка входа. Таблицы создаются миграциями: alembic upgrade head
(в Docker это делается автоматически). Запуск: python bot.py"""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import load_config
from database import Database
from handlers import admin, user

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


async def main() -> None:
    config = load_config()

    db = Database(config.database_url)
    await db.init()

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    # Прокидываем зависимости в хендлеры (доступны как аргументы db / config).
    dp["db"] = db
    dp["config"] = config

    dp.include_router(admin.router)  # admin раньше — у него команда /bookings
    dp.include_router(user.router)

    logging.info("Бот запущен")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот остановлен")
