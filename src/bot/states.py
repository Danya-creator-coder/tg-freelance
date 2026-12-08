from aiogram.fsm.state import State, StatesGroup


class ProfileSetup(StatesGroup):
    stack = State()
    tags = State()
