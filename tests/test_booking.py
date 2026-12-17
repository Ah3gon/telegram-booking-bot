import unittest
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from sqlalchemy import create_engine, update
from sqlalchemy.exc import IntegrityError

from handlers.user import confirm_yes
from models import Base, Booking, Service
from utils import all_time_slots, available_slots, normalize_phone


class ScheduleTests(unittest.TestCase):
    def test_hours(self):
        self.assertEqual(all_time_slots(10, 11, 30), ["10:00", "10:30"])

    def test_bad_step(self):
        with self.assertRaises(ValueError):
            all_time_slots(10, 11, 0)

    @patch("utils.now_local", return_value=datetime(2026, 12, 17, 10, 15))
    def test_only_future_free_slots(self, clock):
        cfg = SimpleNamespace(work_start=10, work_end=13, slot_minutes=60)
        self.assertEqual(available_slots(date(2026, 12, 17), {"11:00"}, cfg), ["12:00"])

    def test_phone(self):
        self.assertEqual(normalize_phone("8 (000) 000-00-00"), "+70000000000")
        self.assertIsNone(normalize_phone("123"))

    def test_cancel_releases_slot(self):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        with engine.begin() as conn:
            conn.execute(Service.__table__.insert(), dict(id=1, name="Demo", price=1, duration_min=60))
            slot = dict(service_id=1, client_name="Test", phone="test",
                        date="2030-01-01", time="11:00")
            insert = Booking.__table__.insert()
            conn.execute(insert, dict(slot, user_id=1))
            with self.assertRaises(IntegrityError):
                conn.execute(insert, dict(slot, user_id=2))
            conn.execute(update(Booking).where(Booking.user_id == 1).values(status="cancelled"))
            conn.execute(insert, dict(slot, user_id=2))


class ConfirmationTests(unittest.IsolatedAsyncioTestCase):
    async def confirm(self, booking_id):
        cb, state, db, bot = AsyncMock(), AsyncMock(), AsyncMock(), AsyncMock()
        cb.from_user = SimpleNamespace(id=1, username=None)
        state.get_data.return_value = dict(date="2030-01-01", time="11:00",
            service_id=1, service_name="Demo", client_name="Test", phone="test")
        db.add_booking.return_value = booking_id
        await confirm_yes(cb, state, db, SimpleNamespace(admin_id=2), bot)
        state.clear.assert_awaited_once()
        db.add_booking.assert_awaited_once()
        return cb.message.edit_text.await_args.args[0], bot

    async def test_confirmation(self):
        message, bot = await self.confirm(1)
        self.assertIn("Вы записаны", message)
        bot.send_message.assert_awaited_once()

    async def test_conflict(self):
        message, bot = await self.confirm(None)
        self.assertIn("заняли", message)
        bot.send_message.assert_not_awaited()
