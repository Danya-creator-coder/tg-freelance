from html import escape

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery, Message, MessageOriginChannel, MessageOriginChat
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.cards import render_order_card
from src.bot.keyboards.inline import order_keyboard
from src.bot.keyboards.reply import MENU_BUTTONS
from src.db.orders import create_order, get_order
from src.db.users import get_user, upsert_user
from src.services.ai_service import analyze_order, generate_pitch
from src.services.deduplicator import content_hash

router = Router()
MIN_AUTO_SCORE = 40


def _forward_source(message: Message) -> tuple[int | None, int | None, str | None]:
    origin = message.forward_origin
    if isinstance(origin, MessageOriginChannel):
        username = origin.chat.username
        url = f"https://t.me/{username}/{origin.message_id}" if username else None
        return origin.chat.id, origin.message_id, url
    if isinstance(origin, MessageOriginChat) and origin.sender_chat is not None:
        return origin.sender_chat.id, None, None
    return None, None, None


@router.callback_query(F.data.startswith("pitch:"))
async def send_pitch(callback: CallbackQuery, session: AsyncSession) -> None:
    raw_id = (callback.data or "").split(":", 1)[1]
    if not raw_id.isdigit():
        await callback.answer("Замовлення не знайдено", show_alert=True)
        return
    user = await get_user(session, callback.from_user.id)
    if user is None or not (user.stack and user.stack.strip()):
        await callback.answer("Спочатку заповни навички в меню", show_alert=True)
        return
    order = await get_order(session, int(raw_id))
    if order is None:
        await callback.answer("Замовлення не знайдено", show_alert=True)
        return

    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    placeholder = await callback.message.answer("✍️ Пишу відгук…")
    try:
        pitch = await generate_pitch(order.text, user.stack)
    except Exception:
        logger.exception("Не вдалося згенерувати відгук")
        await placeholder.edit_text("Не вдалося згенерувати відгук. Спробуй ще раз.")
        return
    if not pitch:
        await placeholder.edit_text(". Спробуй ще раз.")
        return
    await placeholder.edit_text(f"✍️ <b>Відгук</b>\n\n{escape(pitch)}")


@router.message(StateFilter(None), F.text, ~F.text.startswith("/"), ~F.text.in_(MENU_BUTTONS))
async def preview_forwarded_order(message: Message, session: AsyncSession) -> None:
    text = message.text.strip()
    if not text:
        return
    user = await upsert_user(session, message.from_user)
    if not (user.stack and user.stack.strip()):
        await message.answer("Спочатку заповни навички: ⚙️ Налаштувати навички")
        return

    wait = await message.answer("🔎 Дивлюся пост…")
    try:
        analysis = await analyze_order(text, user.stack)
    except Exception:
        logger.exception("Не вдалося розібрати пересланий пост")
        await wait.edit_text("Не вдалося розібрати пост. ")
        return

    chat_id, message_id, post_url = _forward_source(message)
    order = await create_order(
        session,
        text=text,
        summary=analysis["summary"],
        budget=analysis["budget"],
        contact=analysis["contact"],
        post_url=post_url,
        source_chat_id=chat_id,
        source_message_id=message_id,
        content_hash=content_hash(text),
    )
    note = None
    if not analysis["is_order"] or analysis["match_score"] < MIN_AUTO_SCORE:
        note = "У пошуку такий пост не показався б: це не замовлення або збіг нижче 40%."
    await wait.edit_text(
        render_order_card(analysis, text=text, note=note),
        reply_markup=order_keyboard(order.id, post_url),
    )