import asyncio
import selectors
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import ErrorEvent, Message
from loguru import logger
from sqlalchemy.exc import SQLAlchemyError
from telethon import TelegramClient

from src.bot.handlers import menu, orders, search, start
from src.bot.middlewares.db import DbSessionMiddleware
from src.config import settings
from src.db.session import session_factory
from src.services.deduplicator import close_redis, redis_client


async def on_error(event: ErrorEvent) -> None:
    logger.exception("Помилка під час обробки апдейта: {}", event.exception)
    if not isinstance(event.exception, SQLAlchemyError):
        return
    message = event.update.message
    if message is None and event.update.callback_query is not None:
        message = event.update.callback_query.message
    if isinstance(message, Message):
        await message.answer(
            "База даних недоступна."

        )


async def main() -> None:
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

    tg_client = TelegramClient(settings.telegram_session, settings.api_id, settings.api_hash)
    await tg_client.start()

    dp = Dispatcher()
    dp["redis"] = redis_client()
    dp["tg_client"] = tg_client
    dp.update.middleware(DbSessionMiddleware(session_factory))
    dp.include_router(start.router)
    dp.include_router(menu.router)
    dp.include_router(search.router)
    dp.include_router(orders.router)
    dp.errors.register(on_error)

    logger.info("Бот запущено")
    try:
        await dp.start_polling(bot)
    finally:
        await tg_client.disconnect()
        await close_redis()
        await bot.session.close()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.run(
            main(),
            loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
        )
    else:
        asyncio.run(main())