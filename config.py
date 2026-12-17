"""Конфигурация бота. Все секреты и настройки берутся из .env."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    bot_token: str          # токен от @BotFather
    admin_id: int           # Telegram ID администратора (кому падают заявки)
    database_url: str = ""

    # Рабочие часы мастера и шаг слота (минуты)
    work_start: int = 10    # начало рабочего дня (10:00)
    work_end: int = 19      # конец рабочего дня (19:00)
    slot_minutes: int = 60  # длительность одного слота
    days_ahead: int = 7     # на сколько дней вперёд можно записаться


def load_config() -> Config:
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError(
            "BOT_TOKEN не задан. Скопируйте .env.example в .env и впишите токен."
        )
    return Config(
        bot_token=token,
        admin_id=int(os.getenv("ADMIN_ID", "0")),
        database_url=os.environ["DATABASE_URL"],
    )
