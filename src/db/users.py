from aiogram.types import User as TelegramUser
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import User


def _full_name(tg_user: TelegramUser) -> str:
    return " ".join(part for part in (tg_user.first_name, tg_user.last_name) if part)


async def get_user(session: AsyncSession, telegram_id: int) -> User | None:
    return await session.scalar(select(User).where(User.telegram_id == telegram_id))


async def list_active_users(session: AsyncSession) -> list[User]:
    """Пользователи с включённым поиском, заполненным стеком и ключевыми словами."""
    stmt = select(User).where(
        User.search_enabled.is_(True),
        User.stack.is_not(None),
        func.length(func.trim(User.stack)) > 0,
        func.cardinality(User.tags) > 0,
    )
    return list(await session.scalars(stmt))


async def upsert_user(session: AsyncSession, tg_user: TelegramUser) -> User:
    user = await get_user(session, tg_user.id)
    full_name = _full_name(tg_user)
    if user is None:
        user = User(telegram_id=tg_user.id, username=tg_user.username, full_name=full_name)
        session.add(user)
    else:
        user.username = tg_user.username
        user.full_name = full_name
    await session.commit()
    await session.refresh(user)
    return user


async def save_skills(session: AsyncSession, user: User, stack: str, tags: list[str]) -> User:
    user.stack = stack
    user.tags = tags
    await session.commit()
    await session.refresh(user)
    return user


async def set_search(session: AsyncSession, user: User, enabled: bool) -> User:
    user.search_enabled = enabled
    await session.commit()
    await session.refresh(user)
    return user
