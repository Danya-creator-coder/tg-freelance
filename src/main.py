
import asyncio

from aiogram import Bot, Dispatcher
from loguru import logger

from src.bot.handlers import start
from src.config import settings


async def main() -> None:
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()
    dp.include_router(start.router)

    logger.info("Бот запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())