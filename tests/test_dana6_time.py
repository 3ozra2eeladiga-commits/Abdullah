"""Pickup replies at the selected branch, including late arrivals and time corrections."""
import datetime
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import brain as b, db


class PickupHours(unittest.TestCase):
    def setUp(self):
        self.c = "tg:pickup6_" + self._testMethodName
        self.city = "Пятигорск"
        db.set_city(self.c, self.city)
        db.set_setting("chosen:" + self.c, "demo")
        db.add_message(self.c, "user", "Самовывоз")
        self.clock = self.enterContext(patch.object(b.datetime, "datetime", wraps=datetime.datetime))
        self.now(21, 24)
        self.enterContext(patch.object(b.llm, "complete", return_value="Открытку добавим?"))

    def now(self, hour, minute):
        self.clock.now.return_value = datetime.datetime(2026, 12, 20, hour, minute, tzinfo=b._MSK)

    def branch(self, n=0):
        self.shop = b._shop_full(b._city_shops(self.city)[n][0])
        db.set_setting("pickup_shop:" + self.c, self.shop)

    def prompt(self, question):
        db.set_setting("lastq:" + self.c, question)
        db.add_message(self.c, "assistant", question)

    def ask(self, text):
        reply = b.respond(self.c, text)
        self.assertFalse(reply.order)
        return reply.text

    def test_select_branch_before_closing(self):
        self.prompt(b.PICKUP_Q_HEAD)
        text = self.ask("1")
        self.assertIn("до 22:00", text)
        self.assertIn("Когда сможете", text)
        self.assertIn("успеем ли", text)

    def test_pick_branch_before_checking_arrival(self):
        self.now(21, 42)
        self.prompt(b.PICKUP_TIME_Q)
        text = self.ask("Буду минут через десять")
        self.assertTrue(text.startswith(b.PICKUP_Q_HEAD), text)
        self.assertIn("Орджоникидзе", text)
        self.assertIn("Украинская", text)
        self.assertFalse(db.get_setting("pickup_shop:" + self.c))
        self.ask("1")
        order = b._apply_client_state({"получение": "самовывоз"}, self.c, self.city)
        self.assertEqual(order["время"], "21:52")
        self.assertIn("Орджоникидзе", order["адрес"])

    def test_ambiguous_nine(self):
        self.now(18, 30)
        self.branch()
        self.prompt(b.PICKUP_TIME_Q)
        text = self.ask("Заберу в девять")
        self.assertIn("09:00 уже прошло", text)
        self.assertIn("21:00", text)
        self.assertIn("утро", text)
        self.ask("Сегодня вечером")
        order = b._apply_client_state({"получение": "самовывоз"}, self.c, self.city)
        self.assertEqual((order["дата"], order["время"]), ("сегодня", "21:00"))

    def test_explicit_morning_is_not_evening(self):
        self.now(18, 30)
        self.branch()
        self.prompt(b.PICKUP_TIME_Q)
        text = self.ask("Заберу в 9 утра")
        self.assertNotIn("21:00", text)
        self.assertIn("09:00", text)

    def test_tomorrow_near_closing(self):
        self.now(21, 55)
        self.branch()
        self.prompt(b.PICKUP_TIME_Q)
        text = self.ask("Завтра в 10 утра")
        self.assertNotIn("22:00", text)
        self.assertNotIn("закры", text.lower())
        self.assertIn("завтра", text.lower())
        self.assertIn("10:00", text)

    def test_late_today_after_closing(self):
        self.now(22, 5)
        self.branch()
        db.set_setting("asap:" + self.c, "1")
        db.add_message(self.c, "user", "Сегодня в 21:55")
        self.prompt("Заберёте сегодня?")
        text = self.ask("Да, забираю сегодня")
        self.assertIn("закры", text)
        self.assertIn("какой день", text)

    def test_no_asap_confirmation_after_close(self):
        self.now(22, 5)
        self.branch()
        order = {"получение": "самовывоз", "адрес": self.shop, "время": "как можно скорее",
                 "дата": "сегодня", "город": self.city, "_срочно": True, "_магазин_выбран": True,
                 "товары": [{"название": "Букет"}]}
        self.assertEqual(b._order_missing(order, "Самовывоз сегодня как можно скорее", self.c), b._PICKUP_CLOSED)

    def test_latest_pickup_time(self):
        self.branch()
        db.add_message(self.c, "user", "Сегодня")
        self.prompt(b.PICKUP_TIME_Q)
        text = self.ask("В 21:30\nНет, в 21:50")
        self.assertNotIn("21:30", text)
        self.assertIn("21:50", text)
        self.assertIn("до 22:00", text)
        order = b._apply_client_state({"получение": "самовывоз"}, self.c, self.city)
        self.assertEqual(order["время"], "21:50")

    def test_colloquial_correction_near_closing(self):
        self.branch()
        db.add_message(self.c, "user", "Сегодня")
        for correction in ("Ой, в 21:51", "Лучше в 21:51"):
            with self.subTest(correction=correction):
                self.prompt(b.PICKUP_TIME_Q)
                text = self.ask("В 21:27\n" + correction)
                self.assertIn("21:51", text)
                self.assertIn("до 22:00", text)
                self.assertNotIn("21:27", text)

    def test_corrected_time_without_date(self):
        self.branch()
        self.prompt(b.PICKUP_TIME_Q)
        text = self.ask("В 21:30\nНет, в 21:50")
        self.assertIn("21:50", text)
        self.assertIn("до 22:00", text)
        self.assertIn("дату", text)
        self.assertFalse(b._latest_date([m["content"] for m in db.history(self.c, 10) if m["role"] == "user"]))

    def test_hours_only_after_summary(self):
        self.branch(1)
        order = {"получение": "самовывоз", "адрес": self.shop, "время": "21:45"}
        db.set_pending_order(self.c, order)
        self.prompt("Всё верно?")
        text = self.ask("А до скольких вы?")
        self.assertIn("08:00", text)
        self.assertIn("22:00", text)
        self.assertNotIn("07:30", text)
        self.assertNotIn("?", text)
        self.assertEqual(db.get_pending_order(self.c), order)
