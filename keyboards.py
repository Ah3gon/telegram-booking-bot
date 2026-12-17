"""Сборка клавиатур. Модуль чистый: получает данные, возвращает разметку."""
from datetime import date

from aiogram.types import (
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from utils import format_booking, format_date


def main_menu_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="📅 Записаться", callback_data="book:start")
    kb.button(text="🗂 Мои записи", callback_data="menu:my")
    kb.adjust(1)
    return kb.as_markup()


def services_kb(services: list[dict]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for s in services:
        kb.button(
            text=f"{s['name']} · {s['price']}₽",
            callback_data=f"svc:{s['id']}",
        )
    kb.button(text="« Назад", callback_data="menu:main")
    kb.adjust(1)
    return kb.as_markup()


def dates_kb(dates: list[date]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for d in dates:
        kb.button(text=format_date(d), callback_data=f"date:{d.isoformat()}")
    kb.button(text="« Назад", callback_data="book:start")
    kb.adjust(3)
    return kb.as_markup()


def times_kb(slots: list[str]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for t in slots:
        kb.button(text=t, callback_data=f"time:{t}")
    kb.button(text="« Назад", callback_data="book:start")
    kb.adjust(4)
    return kb.as_markup()


def phone_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Отправить мой номер", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def confirm_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Подтвердить", callback_data="confirm:yes")
    kb.button(text="❌ Отменить", callback_data="confirm:no")
    kb.adjust(2)
    return kb.as_markup()


def my_bookings_kb(bookings: list[dict]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for b in bookings:
        kb.button(
            text=f"❌ Отменить {format_booking(b['date'], b['time'])}",
            callback_data=f"cancel:{b['id']}",
        )
    kb.button(text="« В меню", callback_data="menu:main")
    kb.adjust(1)
    return kb.as_markup()
