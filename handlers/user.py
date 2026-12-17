"""Хендлеры клиента: меню, пошаговая запись, просмотр и отмена записей."""
from datetime import date
from html import escape

from aiogram import Bot, F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

import keyboards as kb
from config import Config
from database import Database
from states import Booking
from utils import available_slots, format_date, next_dates, normalize_phone

router = Router()

WELCOME = (
    "👋 <b>Барбершоп «Пример»</b>\n\n"
    "Здесь можно записаться к мастеру за пару кликов.\n"
    "Выберите действие:"
)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(WELCOME, reply_markup=kb.main_menu_kb())


@router.callback_query(F.data == "menu:main")
async def back_to_menu(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text(WELCOME, reply_markup=kb.main_menu_kb())
    await cb.answer()


# ---------- шаг 1: услуга ----------
@router.callback_query(F.data == "book:start")
async def start_booking(cb: CallbackQuery, state: FSMContext, db: Database):
    services = await db.get_services()
    await state.set_state(Booking.choosing_service)
    await cb.message.edit_text("Выберите услугу:", reply_markup=kb.services_kb(services))
    await cb.answer()


@router.callback_query(Booking.choosing_service, F.data.startswith("svc:"))
async def choose_service(cb: CallbackQuery, state: FSMContext, db: Database, config: Config):
    service_id = int(cb.data.split(":")[1])
    service = await db.get_service(service_id)
    if not service:
        await cb.answer("Услуга не найдена", show_alert=True)
        return
    await state.update_data(
        service_id=service_id,
        service_name=service["name"],
        price=service["price"],
    )
    await state.set_state(Booking.choosing_date)
    await cb.message.edit_text(
        f"Услуга: <b>{service['name']}</b>\nВыберите дату:",
        reply_markup=kb.dates_kb(next_dates(config.days_ahead)),
    )
    await cb.answer()


# ---------- шаг 2: дата ----------
@router.callback_query(Booking.choosing_date, F.data.startswith("date:"))
async def choose_date(cb: CallbackQuery, state: FSMContext, db: Database, config: Config):
    iso = cb.data.split(":", 1)[1]
    d = date.fromisoformat(iso)
    booked = await db.get_booked_times(iso)
    slots = available_slots(d, booked, config)
    if not slots:
        await cb.answer("На эту дату нет свободных слотов 😔", show_alert=True)
        return
    await state.update_data(date=iso)
    await state.set_state(Booking.choosing_time)
    await cb.message.edit_text(
        f"Дата: <b>{format_date(d)}</b>\nВыберите время:",
        reply_markup=kb.times_kb(slots),
    )
    await cb.answer()


# ---------- шаг 3: время ----------
@router.callback_query(Booking.choosing_time, F.data.startswith("time:"))
async def choose_time(cb: CallbackQuery, state: FSMContext):
    t = cb.data.split(":", 1)[1]  # 'time:10:00' -> '10:00'
    await state.update_data(time=t)
    await state.set_state(Booking.entering_name)
    await cb.message.edit_text("Как вас зовут? Напишите имя:")
    await cb.answer()


# ---------- шаг 4: имя ----------
@router.message(Booking.entering_name, F.text)
async def enter_name(message: Message, state: FSMContext):
    name = message.text.strip()
    if not 1 <= len(name) <= 64:
        await message.answer("Имя должно быть от 1 до 64 символов. Напишите ещё раз:")
        return
    await state.update_data(client_name=name)
    await state.set_state(Booking.entering_phone)
    await message.answer(
        "Оставьте номер телефона — нажмите кнопку ниже или напишите его вручную:",
        reply_markup=kb.phone_kb(),
    )


# ---------- шаг 5: телефон (контактом или текстом) ----------
@router.message(Booking.entering_phone, F.contact)
async def enter_phone_contact(message: Message, state: FSMContext):
    phone = message.contact.phone_number
    await _show_summary(message, state, normalize_phone(phone) or phone)


@router.message(Booking.entering_phone, F.text)
async def enter_phone_text(message: Message, state: FSMContext):
    phone = normalize_phone(message.text)
    if phone is None:
        await message.answer(
            "Не похоже на номер телефона 🤔\n"
            "Напишите в формате +7 900 123-45-67 или нажмите кнопку ниже."
        )
        return
    await _show_summary(message, state, phone)


async def _show_summary(message: Message, state: FSMContext, phone: str):
    await state.update_data(phone=phone)
    data = await state.get_data()
    d = date.fromisoformat(data["date"])
    summary = (
        "Проверьте данные записи:\n\n"
        f"💈 Услуга: <b>{data['service_name']}</b>\n"
        f"💰 Цена: <b>{data['price']}₽</b>\n"
        f"📅 Дата: <b>{format_date(d)}</b>\n"
        f"🕒 Время: <b>{data['time']}</b>\n"
        f"👤 Имя: <b>{escape(data['client_name'])}</b>\n"
        f"📞 Телефон: <b>{escape(phone)}</b>"
    )
    await state.set_state(Booking.confirming)
    # Убираем reply-клавиатуру и показываем кнопки подтверждения.
    await message.answer("Почти готово 👇", reply_markup=ReplyKeyboardRemove())
    await message.answer(summary, reply_markup=kb.confirm_kb())


# ---------- шаг 6: подтверждение ----------
@router.callback_query(Booking.confirming, F.data == "confirm:yes")
async def confirm_yes(
    cb: CallbackQuery, state: FSMContext, db: Database, config: Config, bot: Bot
):
    data = await state.get_data()

    booking_id = await db.add_booking(
        user_id=cb.from_user.id,
        username=cb.from_user.username,
        service_id=data["service_id"],
        client_name=data["client_name"],
        phone=data["phone"],
        date=data["date"],
        time=data["time"],
    )
    if booking_id is None:
        await cb.message.edit_text(
            "К сожалению, этот слот только что заняли 😔\n"
            "Начните запись заново.",
            reply_markup=kb.main_menu_kb(),
        )
        await state.clear()
        await cb.answer()
        return

    d = date.fromisoformat(data["date"])
    await cb.message.edit_text(
        f"✅ Готово! Вы записаны на <b>{format_date(d)} в {data['time']}</b>.\n"
        "Ждём вас 💈",
        reply_markup=kb.main_menu_kb(),
    )
    await state.clear()
    await cb.answer("Запись создана")

    # Уведомление администратору.
    if config.admin_id:
        uname = f"@{cb.from_user.username}" if cb.from_user.username else "—"
        await bot.send_message(
            config.admin_id,
            f"🔔 <b>Новая запись #{booking_id}</b>\n"
            f"💈 {data['service_name']}\n"
            f"📅 {format_date(d)} в {data['time']}\n"
            f"👤 {escape(data['client_name'])} ({uname})\n"
            f"📞 {escape(data['phone'])}",
        )


@router.callback_query(Booking.confirming, F.data == "confirm:no")
async def confirm_no(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text("Запись отменена.", reply_markup=kb.main_menu_kb())
    await cb.answer()


# ---------- мои записи / отмена ----------
@router.callback_query(F.data == "menu:my")
async def my_bookings(cb: CallbackQuery, db: Database):
    bookings = await db.get_user_bookings(cb.from_user.id)
    if not bookings:
        await cb.message.edit_text(
            "У вас пока нет активных записей.", reply_markup=kb.main_menu_kb()
        )
        await cb.answer()
        return
    lines = ["<b>Ваши записи:</b>\n"]
    for b in bookings:
        d = date.fromisoformat(b["date"])
        lines.append(f"• {b['service_name']} — {format_date(d)} в {b['time']}")
    await cb.message.edit_text(
        "\n".join(lines), reply_markup=kb.my_bookings_kb(bookings)
    )
    await cb.answer()


@router.callback_query(F.data.startswith("cancel:"))
async def cancel_booking(cb: CallbackQuery, db: Database):
    booking_id = int(cb.data.split(":")[1])
    ok = await db.cancel_booking(booking_id, cb.from_user.id)
    await cb.answer("Запись отменена" if ok else "Не удалось отменить", show_alert=True)
    bookings = await db.get_user_bookings(cb.from_user.id)
    if not bookings:
        await cb.message.edit_text(
            "У вас больше нет активных записей.", reply_markup=kb.main_menu_kb()
        )
        return
    lines = ["<b>Ваши записи:</b>\n"]
    for b in bookings:
        d = date.fromisoformat(b["date"])
        lines.append(f"• {b['service_name']} — {format_date(d)} в {b['time']}")
    await cb.message.edit_text("\n".join(lines), reply_markup=kb.my_bookings_kb(bookings))
