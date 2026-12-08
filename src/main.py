import asyncio
import selectors
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import ErrorEvent, Message
from loguru import logger
from sqlalchemy.exc import SQLAlchemyError

from src.bot.handlers import menu, start
from src.bot.middlewares.db import DbSessionMiddleware
from src.config import settings
from src.db.session import session_factory


async def on_error(event: ErrorEvent) -> None:
    logger.exception("Ошибка при обработке апдейта: {}", event.exception)
    if not isinstance(event.exception, SQLAlchemyError):
        return
    message = event.update.message
    if message is None and event.update.callback_query is not None:
        message = event.update.callback_query.message
    if isinstance(message, Message):
        await message.answer(
            "База данных недоступна. Проверь DATABASE_URL в .env "
            "и примени миграции: alembic upgrade head."
        )


async def main() -> None:
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.update.middleware(DbSessionMiddleware(session_factory))
    dp.include_router(start.router)
    dp.include_router(menu.router)
    dp.errors.register(on_error)

    logger.info("Бот запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.run(
            main(),
            loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
        )
    else:
        asyncio.run(main())
