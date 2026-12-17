"""Хендлеры администратора: список ближайших записей."""
from datetime import date
from html import escape

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from config import Config
from database import Database
from utils import format_date

router = Router()


@router.message(Command("bookings"))
async def cmd_bookings(message: Message, db: Database, config: Config):
    # Доступ только администратору.
    if message.from_user.id != config.admin_id:
        return
    rows = await db.get_upcoming()
    if not rows:
        await message.answer("Ближайших записей нет.")
        return
    lines = ["<b>📋 Ближайшие записи:</b>\n"]
    for b in rows:
        d = date.fromisoformat(b["date"])
        uname = f"@{b['username']}" if b["username"] else "—"
        lines.append(
            f"#{b['id']} · {format_date(d)} {b['time']}\n"
            f"   {b['service_name']} — {escape(b['client_name'])} ({uname}), {escape(b['phone'])}"
        )
    await message.answer("\n".join(lines))
