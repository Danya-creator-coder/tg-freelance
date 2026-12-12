from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from loguru import logger
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession
from telethon import TelegramClient

from src.bot.cards import render_order_card
from src.bot.keyboards.inline import order_keyboard
from src.bot.keyboards.reply import BTN_FIND
from src.config import settings
from src.db.orders import create_order
from src.db.users import upsert_user
from src.services.ai_service import analyze_order
from src.services.deduplicator import content_hash
from src.services.search_service import check_limit, find_next_order, forget_post

router = Router()
MIN_SCORE = 40
MAX_AI_CHECKS = 5


@router.message(F.text == BTN_FIND)
async def find_order(
    message: Message,
    session: AsyncSession,
    state: FSMContext,
    redis: Redis,
    tg_client: TelegramClient,
) -> None:
    await state.clear()
    user = await upsert_user(session, message.from_user)

    if not user.search_enabled:
        await message.answer("🔴 Пошук вимкнено. Увімкни його кнопкою «Пошук» у меню.")
        return
    if not user.tags:
        await message.answer("⚙️ Спочатку вкажи свої навички: «Налаштувати навички».")
        return

    wait = await check_limit(redis, user.telegram_id)
    if wait:
        await message.answer(
            f"⏳ Ліміт пошуків вичерпано. Спробуй знову через {wait // 60 + 1} хв."
        )
        return

    status = await message.answer("🔎 Шукаю свіжі замовлення…")
    skills = f"{user.stack or ''}\nКлючові слова: {', '.join(user.tags)}"

    try:
        for _ in range(MAX_AI_CHECKS):
            post = await find_next_order(redis, tg_client, user.telegram_id, user.tags)
            if post is None:
                break
            try:
                analysis = await analyze_order(post.text, skills)
            except Exception:
                logger.exception("ШІ не зміг розібрати пост")
                await forget_post(redis, user.telegram_id, post.id)
                await status.edit_text("⚠️ Не вдалося обробити замовлення. Спробуй ще раз трохи пізніше.")
                return

            if not analysis["is_order"] or analysis["match_score"] < MIN_SCORE:
                continue

            order = await create_order(
                session,
                text=post.text,
                summary=analysis["summary"],
                budget=analysis["budget"],
                contact=analysis["contact"],
                post_url=post.url,
                source_chat_id=post.chat_id,
                source_message_id=post.id,
                content_hash=content_hash(post.text),
            )
            await status.edit_text(
                render_order_card(analysis, text=post.text),
                reply_markup=order_keyboard(order.id, post.url),
            )
            return
    except Exception:
        logger.exception("Помилка пошуку замовлень")
        await status.edit_text("⚠️ Не вдалося отримати замовлення. Спробуй пізніше.")
        return

    await status.edit_text(
        f"😔 Нових замовлень за твоєю темою за останні {settings.max_order_age_hours} год "
        "поки немає. Зазирни пізніше!"
    )