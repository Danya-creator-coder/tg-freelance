from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_FIND = "🔍 Знайти замовлення"
BTN_PROFILE = "👤 Мій профіль"
BTN_SKILLS = "⚙️ Налаштувати навички"
BTN_SEARCH_ON = "🟢 Пошук: УВІМК"
BTN_SEARCH_OFF = "🔴 Пошук: ВИМК"

MENU_BUTTONS = {BTN_FIND, BTN_PROFILE, BTN_SKILLS, BTN_SEARCH_ON, BTN_SEARCH_OFF}


def main_menu(search_on: bool = True) -> ReplyKeyboardMarkup:
    toggle = BTN_SEARCH_ON if search_on else BTN_SEARCH_OFF
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_FIND)],
            [KeyboardButton(text=BTN_PROFILE), KeyboardButton(text=BTN_SKILLS)],
            [KeyboardButton(text=toggle)],
        ],
        resize_keyboard=True,
    )
