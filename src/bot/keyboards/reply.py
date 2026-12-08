from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_PROFILE = "👤 Мой профиль"
BTN_SKILLS = "⚙️ Настроить навыки"
BTN_SEARCH_ON = "🟢 Поиск: ВКЛ"
BTN_SEARCH_OFF = "🔴 Поиск: ВЫКЛ"
MENU_BUTTONS = {BTN_PROFILE, BTN_SKILLS, BTN_SEARCH_ON, BTN_SEARCH_OFF}


def main_menu(search_enabled: bool = True) -> ReplyKeyboardMarkup:
    search_button = BTN_SEARCH_ON if search_enabled else BTN_SEARCH_OFF
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_PROFILE)],
            [KeyboardButton(text=BTN_SKILLS)],
            [KeyboardButton(text=search_button)],
        ],
        resize_keyboard=True,
    )
