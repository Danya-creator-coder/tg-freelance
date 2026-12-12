from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def profile_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Змінити дані", callback_data="profile:edit")],
        ]
    )


def order_keyboard(order_id: int, post_url: str | None) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="✍️ Згенерувати відгук", callback_data=f"pitch:{order_id}")],
    ]
    if post_url:
        rows.append([InlineKeyboardButton(text="🔗 Перейти до замовлення", url=post_url)])
    return InlineKeyboardMarkup(inline_keyboard=rows)
