from datetime import datetime, timedelta, timezone

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from loguru import logger
from telethon import TelegramClient, events

from src.bot.cards import render_order_card
from src.bot.keyboards.inline import order_keyboard
from src.config import settings
from src.db.orders import create_order
from src.db.session import session_factory
from src.db.users import list_active_users
from src.services.ai_service import analyze_order
from src.services.deduplicator import content_hash, forget, is_duplicate

MIN_TEXT_LENGTH = 25
MAX_AGE = timedelta(minutes=15)
MIN_SCORE = 60


def _is_fresh(message_date: datetime) -> bool:
    if message_date.tzinfo is None:
        message_date = message_date.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - message_date <= MAX_AGE


def _keyword_hit(text: str, tags: list[str]) -> bool:
    haystack = text.casefold()
    return any(tag.strip() and tag.casefold() in haystack for tag in tags)


def _post_url(chat_id: int, message_id: int, username: str | None) -> str | None:
    if username:
        return f"https://t.me/{username}/{message_id}"
    raw_id = str(chat_id)
    if raw_id.startswith("-100"):
        return f"https://t.me/c/{raw_id[4:]}/{message_id}"
    return None


async def process_new_post(bot: Bot, event: events.NewMessage.Event) -> None:
    message = event.message
    if message is None or message.date is None or not _is_fresh(message.date):
        return
    text = (message.message or "").strip()
    if len(text) <= MIN_TEXT_LENGTH:
        return
    if await is_duplicate(text):
        logger.info("Пост уже был за последние 7 дней, пропускаю")
        return

    try:
        await _dispatch_post(bot, event, text)
    except Exception:
        await forget(text)
        raise


async def _dispatch_post(bot: Bot, event: events.NewMessage.Event, text: str) -> None:
    message = event.message
    if message is None:
        return
    async with session_factory() as session:
        users = [user for user in await list_active_users(session) if _keyword_hit(text, user.tags)]
        if not users:
            return

        chat = await event.get_chat()
        username = getattr(chat, "username", None)
        post_url = _post_url(event.chat_id, message.id, username)
        order_id: int | None = None
        failures = 0

        for user in users:
            try:
                analysis = await analyze_order(text, user.stack or "")
            except Exception:
                failures += 1
                logger.exception("Ai-шка не разобрал пост для пользователя {}", user.telegram_id)
                continue
            if not analysis["is_order"] or analysis["match_score"] < MIN_SCORE:
                logger.info(
                    "Пост не прошёл фильтр: is_order={} score={}",
                    analysis["is_order"],
                    analysis["match_score"],
                )
                continue
            if order_id is None:
                order = await create_order(
                    session,
                    text=text,
                    summary=analysis["summary"],
                    budget=analysis["budget"],
                    contact=analysis["contact"],
                    post_url=post_url,
                    source_chat_id=event.chat_id,
                    source_message_id=message.id,
                    content_hash=content_hash(text),
                )
                order_id = order.id
            try:
                await bot.send_message(
                    user.telegram_id,
                    render_order_card(analysis),
                    reply_markup=order_keyboard(order_id, post_url),
                )
            except TelegramAPIError:
                logger.exception("Не удалось отправить карточку пользователю {}", user.telegram_id)
                continue
            logger.info("Карточка заказа отправлена, score={}", analysis["match_score"])

        if failures == len(users):
            raise RuntimeError("Аишка не разобрал пост ни для одного пользователя")


async def run_listener(bot: Bot) -> None:
    if not settings.api_id or not settings.api_hash:
        logger.error(
            "API_ID и API_HASH не заданы. Слушатель каналов не запущен. "
            "Возьми их на https://my.telegram.org и добавь в .env."
        )
        return
    chats = settings.target_chats_list
    if not chats:
        logger.error("TARGET_CHATS пуст. Слушатель каналов не запущен.")
        return

    client = TelegramClient("radar_session", settings.api_id, settings.api_hash)

    @client.on(events.NewMessage(chats=chats))
    async def on_new_message(event: events.NewMessage.Event) -> None:
        try:
            await process_new_post(bot, event)
        except Exception:
            logger.exception("Не удалось обработать новый пост")

    await client.start()
    logger.info("Слушаю новые посты: {}", ", ".join(map(str, chats)))
    try:
        await client.run_until_disconnected()
    finally:
        if client.is_connected():
            await client.disconnect()
