from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.keyboards.inline import profile_keyboard
from src.bot.keyboards.reply import BTN_PROFILE, BTN_SEARCH_OFF, BTN_SEARCH_ON, BTN_SKILLS, main_menu
from src.bot.states import ProfileSetup
from src.db.models import User
from src.db.users import save_skills, set_search, upsert_user

router = Router()


def parse_tags(text: str) -> list[str]:
    tags: list[str] = []
    seen: set[str] = set()
    for part in text.split(","):
        tag = part.strip().lower()
        if tag and tag not in seen:
            seen.add(tag)
            tags.append(tag)
    return tags


def render_profile(user: User) -> str:
    status = "🟢 включен" if user.search_enabled else "🔴 выключен"
    stack = escape(user.stack) if user.stack else "ещё не заполнено"
    tags = escape(", ".join(user.tags)) if user.tags else "ещё не заполнено"
    return f"👤 <b>Мой профиль</b>\n\nПоиск: {status}\nСтек: {stack}\nТеги: {tags}"


async def ask_stack(message: Message, state: FSMContext) -> None:
    await state.set_state(ProfileSetup.stack)
    await message.answer("Опиши свой стек и опыт одним сообщением.")


@router.message(F.text == BTN_PROFILE)
async def show_profile(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    user = await upsert_user(session, message.from_user)
    await message.answer(render_profile(user), reply_markup=profile_keyboard())


@router.message(F.text == BTN_SKILLS)
async def start_skills(message: Message, state: FSMContext) -> None:
    await ask_stack(message, state)


@router.callback_query(F.data == "profile:edit")
async def edit_profile(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    if isinstance(callback.message, Message):
        await ask_stack(callback.message, state)


@router.message(F.text.in_({BTN_SEARCH_ON, BTN_SEARCH_OFF}))
async def switch_search(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    user = await upsert_user(session, message.from_user)
    user = await set_search(session, user, enabled=message.text == BTN_SEARCH_OFF)
    if user.search_enabled:
        text = "🟢 Поиск включен. Буду присылать подходящие заказы."
    else:
        text = "🔴 Поиск выключен. Рассылка остановлена."
    await message.answer(text, reply_markup=main_menu(user.search_enabled))


@router.message(ProfileSetup.stack, F.text)
async def save_stack(message: Message, state: FSMContext) -> None:
    stack = message.text.strip()
    if not stack:
        await message.answer("Напиши описание стека текстом.")
        return
    await state.update_data(stack=stack)
    await state.set_state(ProfileSetup.tags)
    await message.answer("Напиши ключевые слова через запятую.\nНапример: python, aiogram, postgresql")


@router.message(ProfileSetup.tags, F.text)
async def save_tags(message: Message, session: AsyncSession, state: FSMContext) -> None:
    tags = parse_tags(message.text)
    if not tags:
        await message.answer("Нужен хотя бы один тег. Напиши слова через запятую.")
        return
    data = await state.get_data()
    user = await upsert_user(session, message.from_user)
    await save_skills(session, user, data["stack"], tags)
    await state.clear()
    await message.answer("✅ Профиль сохранен!", reply_markup=main_menu(user.search_enabled))


@router.message(ProfileSetup.stack)
async def stack_not_text(message: Message) -> None:
    await message.answer("Напиши описание стека текстом.")


@router.message(ProfileSetup.tags)
async def tags_not_text(message: Message) -> None:
    await message.answer("Напиши ключевые слова текстом через запятую.")
