from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👤 Мой профиль")],
            [KeyboardButton(text="⚙️ Настроить навыки")],
            [KeyboardButton(text="🟢 Поиск: ВКЛ")],
        ],
        resize_keyboard=True,
    )