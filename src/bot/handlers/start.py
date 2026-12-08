from html import escape

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.keyboards.reply import main_menu
from src.db.users import upsert_user

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    user = await upsert_user(session, message.from_user)
    await message.answer(
        f"Привет, {escape(message.from_user.first_name)}! 👋\n"
        "Я помогу находить фриланс-заказы под твой стек.",
        reply_markup=main_menu(user.search_enabled),
    )
