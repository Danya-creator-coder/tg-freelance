from html import escape

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.keyboards.reply import main_menu
from src.config import settings
from src.db.users import upsert_user

router = Router()

START_TEXT = (
    "👋 <b>Вітаю, {name}!</b>\n\n"
    "Я знаходжу свіжі фріланс-замовлення з <b>Freelancehunt</b> саме під твою спеціалізацію.\n\n"
    "<b>🚀 Як почати:</b>\n"
    "1️⃣ Натисни <b>⚙️ Налаштувати навички</b>\n"
    "2️⃣ Розкажи, чим ти займаєшся, і впиши ключові слова через кому: "
    "<i>python, ux/ui, моушн-дизайн, telegram-боти…</i>\n"
    "3️⃣ Переконайся, що режим <b>🟢 Пошук</b> увімкнено\n"
    "4️⃣ Натискай <b>🔍 Знайти замовлення</b> і отримуй свіжі пропозиції по одній\n\n"
    "<b>ℹ️ Важливо:</b>\n"
    "⏱ Показую замовлення не старші за {hours} год\n"
    "🛡 Після {limit} пошуків діє пауза {pause} хв, це захист від блокування\n"
    "✍️ Під кожним замовленням можна згенерувати відгук замовнику за допомогою ШІ"
)


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    user = await upsert_user(session, message.from_user)
    await message.answer(
        START_TEXT.format(
            name=escape(message.from_user.first_name),
            hours=settings.max_order_age_hours,
            limit=settings.searches_before_cooldown,
            pause=settings.cooldown_minutes,
        ),
        reply_markup=main_menu(user.search_enabled),
    )
