"""Protected Dana order steps, independent of model and live Telegram."""
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain, db, telegram_bot


class OrderBaseline(unittest.TestCase):
    def setUp(self):
        self.client = "tgb:order_baseline_" + self._testMethodName
        self.city = "Пятигорск"
        db.set_city(self.client, self.city)

    def test_missing_date_before_method_in_checkout_fallback(self):
        with patch.object(brain, "shops_closed_now", return_value=False):
            self.assertEqual(brain._next_question(["Букет №948"], self.city), brain.DATE_ONLY_Q)
        self.assertEqual(brain._next_question(["Букет №948 на завтра"], self.city), brain.WAY_Q)

    def test_model_cannot_ask_method_before_choice(self):
        db.add_message(self.client, "user", "Букет на завтра")
        reply = brain.Reply(text=brain.WAY_Q, city=self.city)
        with patch.object(brain, "_respond_flow", return_value=reply):
            got = brain.respond(self.client, "Покажите варианты")
        self.assertNotIn(brain.WAY_Q, got.text)
        self.assertRegex(got.text.lower(), "цвет|букет|вариант")
        self.assertFalse(db.get_setting("chosen:" + self.client))
        self.assertFalse(got.order)

    def test_model_cannot_skip_missing_date_to_ask_method(self):
        reply = brain.Reply(text=brain.WAY_Q, city=self.city)
        with patch.object(brain, "_respond_flow", return_value=reply):
            got = brain.respond(self.client, "Хочу букет")
        self.assertEqual(got.text, brain.DATE_ONLY_Q)

    def test_candidate_caption_contains_the_catalog_description(self):
        item = {"title": "Букет «Утро»", "price": 4200, "description": "Розы и гортензии"}
        caption = telegram_bot._album_caption(item, 1)
        self.assertIn("1. Букет «Утро» — 4200 ₽", caption)
        self.assertIn("Розы и гортензии", caption)

    def test_only_confirmation_of_current_shown_summary_counts(self):
        order = {"товары": [{"код": "abc123", "название": "Букет"}],
                 "город": self.city, "получение": "самовывоз", "дата": "завтра",
                 "время": "12:00", "заказчик": "Анна, 89000000000"}
        key = "chosen:" + self.client
        db.set_pending_order(self.client, order)
        shown = brain._order_summary(order)
        self.assertIsNone(app._confirm_summary(self.client, "Да", shown))
        db.set_setting(key, "abc123")
        self.assertIsNone(app._confirm_summary(self.client, "Да", ""))
        self.assertIsNone(app._confirm_summary(self.client, "Да, но позже", shown))
        db.set_pending_order(self.client, dict(order, время="13:00"))
        self.assertIsNone(app._confirm_summary(self.client, "Да", shown))
        latest = brain._order_summary(db.get_pending_order(self.client))
        self.assertEqual(app._confirm_summary(self.client, "Всё верно", latest).order["время"], "13:00")
