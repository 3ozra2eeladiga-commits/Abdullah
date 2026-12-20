import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import brain as b, db


class DeliveryDate(unittest.TestCase):
    def setUp(self):
        self.c = "tg:date_" + self._testMethodName
        now = b.datetime.datetime(2026, 12, 20, 18, 6, tzinfo=b._MSK)
        clock = self.enterContext(patch.object(b.datetime, "datetime", wraps=b.datetime.datetime))
        clock.now.return_value = now
        self.enterContext(patch.object(b, "_closed_now_note", return_value=""))
        self.enterContext(patch.object(b.llm, "complete", side_effect=AssertionError("unexpected AI")))

    def say(self, text):
        return b.respond(self.c, text).text

    def prepare(self, delivery="Доставки"):
        db.set_city(self.c, "Пятигорск")
        db.add_message(self.c, "user", delivery)
        db.add_message(self.c, "assistant", "На какой интервал времени вам нужна доставка?")

    def test_greeting(self):
        db.add_message(self.c, "assistant", b.SHORT_CITY)
        self.assertIn("Шалом!", self.say("Шалом"))
        self.say("1")
        self.assertEqual(db.get_city(self.c), "Пятигорск")

    def test_way(self):
        db.set_city(self.c, "Пятигорск")
        db.add_message(self.c, "assistant", "Для доставки или заедете в магазин самостоятельно?")
        self.assertIn("дату", self.say("Доставки"))

    def test_time_first(self):
        self.prepare()
        reply = self.say("9:29")
        self.assertIn("дату", reply)
        self.assertIn("09:29", reply)
        self.assertFalse(db.get_setting("winq:"+self.c))
        self.assertIn("с 08:59 до 09:59", self.say("завтра"))

    def test_today(self):
        self.prepare()
        self.say("9:29")
        self.assertIn("прошло", self.say("сегодня"))
        self.assertFalse(db.get_setting("winq:"+self.c))

    def test_range_before_date(self):
        self.prepare()
        self.assertIn("дату", self.say("с 9 до 11"))
        self.assertFalse(db.get_setting("winok:"+self.c))
        self.assertIn("с 09:00 до 11:00", self.say("завтра"))

    def test_started_window(self):
        self.prepare("Доставка сегодня")
        self.assertNotIn("Предлагаю доставку", self.say("18:20"))
        self.assertFalse(db.get_setting("winq:"+self.c))

    def test_explicit_today(self):
        self.prepare()
        reply = self.say("сегодня в 9:29")
        self.assertIn("Сегодня 09:29 уже прошло", reply)
        self.assertIn("более позднее", reply)
        self.assertNotIn("дату", reply)
        self.assertFalse(db.get_setting("winq:"+self.c))

    def test_nine(self):
        self.prepare()
        self.assertIn("Сегодня 09:00 уже прошло", self.say("в 9"))

    def test_future_without_date(self):
        self.prepare()
        reply = self.say("20:00")
        self.assertIn("дату", reply)
        self.assertNotIn("прошло", reply)
        self.assertIn("сегодня с 19:30 до 20:30", self.say("сегодня"))

    def test_old_undated_offer(self):
        self.prepare()
        db.set_setting("winq:"+self.c, "с 08:59 до 09:59")
        db.set_setting("lastq:"+self.c, "Предлагаю доставку с 08:59 до 09:59")
        self.assertIn("дату", self.say("да"))
        self.assertFalse(db.get_setting("winok:"+self.c))

    def test_expired_confirmation(self):
        self.prepare("Доставка сегодня")
        db.set_setting("winq:"+self.c, "с 08:59 до 09:59")
        db.set_setting("lastq:"+self.c, "Предлагаю доставку сегодня с 08:59 до 09:59")
        self.assertIn("прошло", self.say("да"))
        self.assertFalse(db.get_setting("winok:"+self.c))
        self.assertNotIn("Доставка с 08:59 до 09:59", [m["content"] for m in db.history(self.c, 10)])
