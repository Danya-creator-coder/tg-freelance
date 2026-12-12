from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Order


async def get_order(session: AsyncSession, order_id: int) -> Order | None:
    return await session.get(Order, order_id)


async def create_order(
    session: AsyncSession,
    *,
    text: str,
    summary: str | None,
    budget: str | None,
    contact: str | None,
    post_url: str | None,
    source_chat_id: int | None,
    source_message_id: int | None,
    content_hash: str,
) -> Order:
    if source_chat_id is not None and source_message_id is not None:
        existing = await _by_source(session, source_chat_id, source_message_id)
        if existing is not None:
            return existing

    order = Order(
        text=text,
        summary=summary,
        budget=budget,
        contact=contact,
        post_url=post_url,
        source_chat_id=source_chat_id,
        source_message_id=source_message_id,
        content_hash=content_hash,
    )
    session.add(order)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        if source_chat_id is None or source_message_id is None:
            raise
        existing = await _by_source(session, source_chat_id, source_message_id)
        if existing is None:
            raise
        return existing
    await session.refresh(order)
    return order


async def _by_source(session: AsyncSession, chat_id: int, message_id: int) -> Order | None:
    return await session.scalar(
        select(Order).where(
            Order.source_chat_id == chat_id,
            Order.source_message_id == message_id,
        )
    )
