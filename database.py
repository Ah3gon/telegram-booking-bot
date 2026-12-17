"""Слой БД на SQLAlchemy 2.0 (async) + PostgreSQL.

Таблицы создаются миграциями Alembic (alembic upgrade head).
"""
from sqlalchemy import select, update, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from models import Booking, Service
from utils import now_local

DEFAULT_SERVICES = [
    ("Мужская стрижка", 60, 1200),
    ("Стрижка + борода", 60, 1800),
    ("Камуфляж седины", 45, 1000),
    ("Детская стрижка", 45, 900),
]


def _booking_to_dict(b: Booking, service_name: str, price: int | None = None) -> dict:
    d = {
        "id": b.id, "user_id": b.user_id, "username": b.username,
        "client_name": b.client_name, "phone": b.phone,
        "date": b.date, "time": b.time, "service_name": service_name,
    }
    if price is not None:
        d["price"] = price
    return d


class Database:
    def __init__(self, url: str):
        self.engine = create_async_engine(url, echo=False)
        self.session = async_sessionmaker(self.engine, expire_on_commit=False)

    async def init(self) -> None:
        """Сидирует услуги при первом запуске (таблицы уже созданы Alembic)."""
        async with self.session() as s:
            exists = (await s.execute(select(Service))).scalars().first()
            if exists is None:
                s.add_all(
                    Service(name=n, duration_min=d, price=p)
                    for n, d, p in DEFAULT_SERVICES
                )
                await s.commit()

    # ---------- услуги ----------
    async def get_services(self) -> list[dict]:
        async with self.session() as s:
            result = await s.execute(select(Service).order_by(Service.id))
            return [
                {"id": x.id, "name": x.name,
                 "duration_min": x.duration_min, "price": x.price}
                for x in result.scalars().all()
            ]

    async def get_service(self, service_id: int) -> dict | None:
        async with self.session() as s:
            x = (
                await s.execute(select(Service).where(Service.id == service_id))
            ).scalar_one_or_none()
            if x is None:
                return None
            return {"id": x.id, "name": x.name,
                    "duration_min": x.duration_min, "price": x.price}

    # ---------- записи ----------
    async def get_booked_times(self, date: str) -> set[str]:
        async with self.session() as s:
            result = await s.execute(
                select(Booking.time).where(
                    Booking.date == date, Booking.status == "active"
                )
            )
            return set(result.scalars().all())

    async def add_booking(
        self, user_id, username, service_id, client_name, phone, date, time
    ) -> int | None:
        async with self.session() as s:
            stmt = insert(Booking).values(
                user_id=user_id, username=username, service_id=service_id,
                client_name=client_name, phone=phone, date=date, time=time,
            )
            stmt = stmt.on_conflict_do_nothing(
                index_elements=[Booking.date, Booking.time],
                index_where=text("status = 'active'"),
            ).returning(Booking.id)
            booking_id = (await s.execute(stmt)).scalar_one_or_none()
            await s.commit()
            return booking_id

    async def get_user_bookings(self, user_id: int) -> list[dict]:
        async with self.session() as s:
            result = await s.execute(
                select(Booking, Service)
                .join(Service, Service.id == Booking.service_id)
                .where(Booking.user_id == user_id, Booking.status == "active")
                .order_by(Booking.date, Booking.time)
            )
            return [
                _booking_to_dict(b, svc.name, svc.price) for b, svc in result.all()
            ]

    async def cancel_booking(self, booking_id: int, user_id: int) -> bool:
        async with self.session() as s:
            result = await s.execute(
                update(Booking)
                .where(
                    Booking.id == booking_id,
                    Booking.user_id == user_id,
                    Booking.status == "active",
                )
                .values(status="cancelled")
            )
            await s.commit()
            return result.rowcount > 0

    async def get_upcoming(self) -> list[dict]:
        today = now_local().strftime("%Y-%m-%d")
        async with self.session() as s:
            result = await s.execute(
                select(Booking, Service)
                .join(Service, Service.id == Booking.service_id)
                .where(Booking.status == "active", Booking.date >= today)
                .order_by(Booking.date, Booking.time)
            )
            return [_booking_to_dict(b, svc.name) for b, svc in result.all()]
