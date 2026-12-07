import asyncio
import logging
from html import escape

from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton
)

from sqlalchemy import BigInteger, Boolean, JSON, Text, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


BOT_TOKEN = "8573475225:AAHfOmOYHAj74RBgcwiUp_ly8rIG-99S5fU"
DATABASE_URL = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/mydb"

if not BOT_TOKEN or "В" in BOT_TOKEN:
    raise ValueError("Не указан токен Telegram-бота!")

if "779779779" in DATABASE_URL:
    raise ValueError("PostgreSQL!")

logging.basicConfig(level=logging.INFO)
engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
router = Router(name="profile_settings")

PROFILE = "👤 Мой профиль"
SETTINGS = "⚙️ Настроить навыки"
SEARCH_ON = "🟢 Поиск: ВКЛ"
SEARCH_OFF = "🔴 Поиск: ВЫКЛ"
MAX_STACK, MAX_KEYWORDS, MAX_WORD, MAX_KEYWORDS_TEXT = 1000, 15, 32, 600


class Base(DeclarativeBase):
    pass


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    stack: Mapped[str] = mapped_column(Text, default="", nullable=False)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    search_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ProfileStates(StatesGroup):
    waiting_stack = State()
    waiting_keywords = State()

async def init_db():
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

async def get_profile(user_id: int) -> dict:
    async with SessionLocal() as db:
        result = await db.execute(select(UserProfile).where(UserProfile.user_id == user_id))
        profile = result.scalar_one_or_none()

        if profile is None:
            return {"stack": "", "keywords": [], "search_enabled": False}

        words = profile.keywords if isinstance(profile.keywords, list) else []

        return {
            "stack": profile.stack or "",
            "keywords": [w.strip() for w in words if isinstance(w, str) and w.strip()],
            "search_enabled": bool(profile.search_enabled)
        }


async def save_profile(user_id: int, stack: str, keywords: list[str]):
    query = insert(UserProfile).values(
        user_id=user_id, stack=stack, keywords=keywords, search_enabled=True
    )

    async with SessionLocal.begin() as db:
        await db.execute(query.on_conflict_do_update(
            index_elements=[UserProfile.user_id],
            set_={
                "stack": query.excluded.stack,
                "keywords": query.excluded.keywords,
                "search_enabled": True
            }
        ))


async def set_search(user_id: int, enabled: bool):
    async with SessionLocal.begin() as db:
        await db.execute(update(UserProfile).where(
            UserProfile.user_id == user_id
        ).values(search_enabled=enabled))


def is_complete(profile: dict) -> bool:
    return bool(profile["stack"].strip() and profile["keywords"])


def main_keyboard(enabled: bool):
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text=PROFILE), KeyboardButton(text=SETTINGS)],
        [KeyboardButton(text=SEARCH_ON if enabled else SEARCH_OFF)]
    ], resize_keyboard=True)


def profile_keyboard(complete: bool):
    label = "✏️ Изменить данные" if complete else "✏️ Заполнить профиль"
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=label, callback_data="profile:edit")
    ]])


def parse_keywords(text: str) -> list[str]:
    if not text.strip() or len(text) > MAX_KEYWORDS_TEXT:
        raise ValueError("Список пустой или превышает 600 символов.")

    words = [word.strip() for word in text.split(",")]

    if any(not word for word in words):
        raise ValueError("Проверь запятые: пустых значений быть не должно.")

    if len(words) > MAX_KEYWORDS:
        raise ValueError(f"Можно добавить максимум {MAX_KEYWORDS} слов.")

    result, seen = [], set()

    for word in words:
        if len(word) > MAX_WORD:
            raise ValueError(f"Ключевое слово не должно быть длиннее {MAX_WORD} символов.")

        if not word.isprintable():
            raise ValueError("Ключевые слова содержат недопустимые символы.")

        if word.casefold() not in seen:
            seen.add(word.casefold())
            result.append(word)

    if not result:
        raise ValueError("Добавь хотя бы одно ключевое слово.")

    return result


async def show_profile(message: Message):
    try:
        profile = await get_profile(message.from_user.id)

    except SQLAlchemyError:
        logging.exception("Profile loading error")
        await message.answer("Не удалось загрузить профиль. Попробуй позже.")
        return

    complete = is_complete(profile)

    status = (
        "🟢 Активен" if profile["search_enabled"] and complete
        else "🔴 Выключен (сначала заполни анкету)" if not complete
        else "🔴 На паузе"
    )

    stack = escape(profile["stack"]) if profile["stack"] else "Не заполнено"
    keywords = ", ".join(
        f"<code>{escape(word)}</code>" for word in profile["keywords"]
    ) or "Не заданы"

    await message.answer(
        f"<b>👤 Твой профиль</b>\n\n"
        f"<b>Статус поиска:</b> {status}\n\n"
        f"<b>О себе и стек:</b>\n{stack}\n\n"
        f"<b>Ключевые слова:</b>\n{keywords}",
        reply_markup=profile_keyboard(complete),
        parse_mode="HTML"
    )


async def start_setup(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(ProfileStates.waiting_stack)

    await message.answer(
        "Напиши коротко о себе и своем стеке: что ты умеешь делать и какие технологии используешь.\n\n"
        "Например: Пишу Telegram-ботов на Python, делаю парсеры и работаю с базами данных.\n\n"
        "Этот текст нейросеть будет использовать для составления откликов заказчикам.\n\n"
        "Для отмены напиши /cancel"
    )


async def toggle_search(message: Message):
    user_id = message.from_user.id

    try:
        profile = await get_profile(user_id)

        if profile["search_enabled"]:
            enabled, answer = False, "🔴 Поиск приостановлен. Новые заказы приходить не будут."

        elif not is_complete(profile):
            await message.answer(
                "Сначала заполни профиль, чтобы включить поиск.",
                reply_markup=main_keyboard(False)
            )
            return

        else:
            enabled, answer = True, "🟢 Поиск включен!"

        await set_search(user_id, enabled)
        await message.answer(answer, reply_markup=main_keyboard(enabled))

    except SQLAlchemyError:
        logging.exception("Search status error")
        await message.answer("Не удалось изменить статус поиска. Попробуй позже.")


async def handle_menu_in_fsm(message: Message, state: FSMContext) -> bool:
    if message.text == PROFILE:
        await state.clear()
        await show_profile(message)

    elif message.text == SETTINGS:
        await start_setup(message, state)

    elif message.text in {SEARCH_ON, SEARCH_OFF}:
        await state.clear()
        await toggle_search(message)

    else:
        return False

    return True


# ОБРАБОТЧИКИ TELEGRAM
@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()

    try:
        profile = await get_profile(message.from_user.id)
        enabled = is_complete(profile) and profile["search_enabled"]

    except SQLAlchemyError:
        logging.exception("Start profile error")
        await message.answer("Ошибка подключения к базе данных.")
        return

    await message.answer(
        "Привет! Выбери нужный раздел:",
        reply_markup=main_keyboard(enabled)
    )


@router.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    await state.clear()

    try:
        profile = await get_profile(message.from_user.id)
        enabled = is_complete(profile) and profile["search_enabled"]

    except SQLAlchemyError:
        logging.exception("Cancel error")
        enabled = False

    await message.answer(
        "Заполнение отменено.",
        reply_markup=main_keyboard(enabled)
    )


@router.message(ProfileStates.waiting_stack)
async def receive_stack(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Отправь обычный текст.")
        return

    if await handle_menu_in_fsm(message, state):
        return

    stack = message.text.strip()

    if stack.startswith("/"):
        await message.answer("Используй /cancel или отправь описание навыков.")
        return

    if not 5 <= len(stack) <= MAX_STACK:
        await message.answer(f"Описание должно содержать от 5 до {MAX_STACK} символов.")
        return

    await state.update_data(stack=stack)
    await state.set_state(ProfileStates.waiting_keywords)

    await message.answer(
        "Отлично! Теперь введи ключевые слова через запятую, по которым искать заказы.\n\n"
        "Например: python, бот, telegram, парсер, скрипт"
    )


@router.message(ProfileStates.waiting_keywords)
async def receive_keywords(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Отправь ключевые слова обычным текстом.")
        return

    if await handle_menu_in_fsm(message, state):
        return

    raw = message.text.strip()

    if raw.startswith("/"):
        await message.answer("Используй /cancel или отправь ключевые слова.")
        return

    try:
        keywords = parse_keywords(raw)

    except ValueError as error:
        await message.answer(f"Ошибка: {escape(str(error))}\nПопробуй еще раз.")
        return

    data = await state.get_data()
    stack = data.get("stack")

    if not isinstance(stack, str) or not stack.strip():
        await state.clear()
        await message.answer("Ошибка анкеты. Начни заполнение заново.")
        return

    try:
        await save_profile(message.from_user.id, stack, keywords)

    except SQLAlchemyError:
        logging.exception("Profile saving error")
        await message.answer("Не удалось сохранить профиль. Попробуй еще раз.")
        return

    await state.clear()

    await message.answer(
        "✅ Готово! Профиль сохранен. Поиск автоматически включен.\n\n"
        "Можешь посмотреть его в разделе «👤 Мой профиль».",
        reply_markup=main_keyboard(True)
    )


@router.callback_query(F.data == "profile:edit")
async def edit_profile(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    if isinstance(callback.message, Message):
        await start_setup(callback.message, state)


@router.message(F.text.in_({PROFILE, SETTINGS, SEARCH_ON, SEARCH_OFF}))
async def menu_buttons(message: Message, state: FSMContext):
    if message.text == PROFILE:
        await show_profile(message)

    elif message.text == SETTINGS:
        await start_setup(message, state)

    else:
        await toggle_search(message)



async def main():
    dp.include_router(router)

    try:
        await init_db()
        logging.info("PostgreSQL connected; bot started")
        await dp.start_polling(bot)

    finally:
        await engine.dispose()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
