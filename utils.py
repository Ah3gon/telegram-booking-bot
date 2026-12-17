"""Утилиты для работы с датами и временными слотами."""
import os
import re
from datetime import date, datetime, timedelta, timezone

# Сервер обычно работает в UTC, а клиенты — по Москве. Без поправки бот
# считал бы «прошедшее время» на 3 часа раньше и предлагал уже ушедшие слоты.
TZ = timezone(timedelta(hours=int(os.getenv("TZ_OFFSET_HOURS", "3"))))


def now_local() -> datetime:
    """Текущее время в часовом поясе барбершопа (без tzinfo, для сравнения со слотами)."""
    return datetime.now(TZ).replace(tzinfo=None)

WEEKDAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def next_dates(days: int) -> list[date]:
    """Список дат, начиная с сегодняшней."""
    today = now_local().date()
    return [today + timedelta(days=i) for i in range(days)]


def format_date(d: date) -> str:
    """date -> 'Пн 30.06'."""
    return f"{WEEKDAYS_RU[d.weekday()]} {d.strftime('%d.%m')}"


def all_time_slots(work_start: int, work_end: int, step_min: int) -> list[str]:
    """Все слоты рабочего дня в формате 'HH:MM'."""
    if step_min <= 0:
        raise ValueError("Шаг записи должен быть положительным")
    slots = []
    minutes = work_start * 60
    end = work_end * 60
    while minutes < end:
        h, m = divmod(minutes, 60)
        slots.append(f"{h:02d}:{m:02d}")
        minutes += step_min
    return slots


def available_slots(d: date, booked: set[str], cfg) -> list[str]:
    """Свободные слоты на дату: без занятых и без уже прошедшего времени."""
    now = now_local()
    result = []
    for s in all_time_slots(cfg.work_start, cfg.work_end, cfg.slot_minutes):
        if s in booked:
            continue
        slot_dt = datetime.combine(d, datetime.strptime(s, "%H:%M").time())
        if slot_dt <= now:  # не предлагаем прошедшее время на сегодня
            continue
        result.append(s)
    return result


def format_booking(date_iso: str, time: str) -> str:
    """'2026-10-23', '15:00' -> 'Пт 23.10 15:00'."""
    return f"{format_date(date.fromisoformat(date_iso))} {time}"


def normalize_phone(raw: str) -> str | None:
    """Проверяет, что введён похожий на правду номер, и приводит его к +7XXXXXXXXXX.

    Принимает «8 900 123-45-67», «+7(900)1234567», «9001234567» и т.п.
    Возвращает None, если цифр слишком мало или много.
    """
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:                       # 9001234567
        digits = "7" + digits
    elif len(digits) == 11 and digits[0] == "8":  # 89001234567
        digits = "7" + digits[1:]
    if not 11 <= len(digits) <= 15:
        return None
    return "+" + digits
