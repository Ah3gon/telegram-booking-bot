"""Состояния машины (FSM) для пошагового сценария записи."""
from aiogram.fsm.state import State, StatesGroup


class Booking(StatesGroup):
    choosing_service = State()
    choosing_date = State()
    choosing_time = State()
    entering_name = State()
    entering_phone = State()
    confirming = State()
