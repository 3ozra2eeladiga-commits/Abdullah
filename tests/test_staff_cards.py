"""Карточки флориста. Только SQLite в памяти и заглушки Telegram."""
import datetime
import os
import unittest
from unittest.mock import patch, Mock

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain, db, telegram_bot as tg


class Cards(unittest.TestCase):
    def setUp(self):
        self.city, self.other = app.catalog.city_names[:2]
        self.today = datetime.datetime.now(app._MSK_TZ).date()
        self.api = Mock(return_value={"message_id": 931})
        for ctx in (patch.object(app, "_biz_today", return_value=self.today),
                    patch.object(tg, "call", self.api), patch.object(tg.config, "is_staff", return_value=True),
                    patch.object(tg, "ensure_staff_keyboard"), patch.object(tg, "staff_city", return_value=self.city),
                    patch.dict(tg._hooks, on_cards=app.on_cards, on_show=app.on_show, on_report=app.on_report)):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.a = self.order("tgb:111", "Роза", "aa")
        self.b = self.order("tgb:222", "Ирис", "bb")
        self.hidden = self.order("tgb:333", "Чужой", "cc", self.other)

    def order(self, client, title, code, city=None):
        oid = db.save_order(client, {"город": city or self.city, "получение": "доставка", "дата": "сегодня",
                                    "время": "20:00–22:00", "упаковка": "крафт", "сумма_товаров": 2100,
                                    "товары": [{"название": title, "код": code, "кол-во": 21}]})
        db.set_setting(f"ostatus:{oid}", "check")
        db.set_setting(f"cardshop:{oid}", city or self.city)
        self.addCleanup(db._exec, "DELETE FROM orders WHERE id=?", (oid,))
        return oid

    def click(self, data):
        tg._handle_callback({"data": data, "id": "test", "from": {"id": 71},
                             "message": {"chat": {"id": 71}, "message_id": 12}}, Mock())
        return self.api.call_args.kwargs

    def test_entry_two_cards(self):
        tg._handle({"text": tg.TODAY_BTN, "chat": {"id": 71}, "from": {"id": 71}}, Mock())
        button = self.api.call_args.kwargs["reply_markup"]["inline_keyboard"][0][0]
        self.assertEqual(button["callback_data"], "cards:open:0")
        msg = self.click(button["callback_data"])
        for word in ("Роза", "Ирис", "крафт", "2100", "20:00", "22:00"):
            self.assertIn(word, msg["text"])
        self.assertNotIn("Чужой", msg["text"])
        self.assertEqual(msg["reply_markup"]["inline_keyboard"][1][2]["callback_data"], f"cards:reply:{self.a}")
        self.assertIsNone(db.client_for_staff_message(71, 12))

    def test_paging_and_reply_stays_with_original_client(self):
        self.order("tgb:111", "Лилия", "dd")
        msg = self.click("cards:page:1")
        self.assertEqual(self.api.call_args.args[0], "editMessageText")
        self.assertIn("Роза", msg["text"])
        self.assertNotIn("Лилия", msg["text"])
        prompt = self.click(f"cards:reply:{self.b}")
        self.assertTrue(prompt["reply_markup"]["force_reply"])
        self.assertEqual(db.client_for_staff_message(71, 931), "tgb:222")
        self.assertEqual(db.get_setting(f"ostatus:{self.b}"), "check")

    def test_exact_photo_after_another_order(self):
        self.order("tgb:111", "Лилия", "dd")
        with patch.object(app.catalog, "get", return_value={"images": ["x"], "title": "Роза"}) as get, \
                patch.object(tg, "send_photo") as photo:
            self.click(f"cards:photo:{self.a}")
            get.assert_called_once_with("aa", self.city)
            self.assertIn("Роза", photo.call_args.kwargs["caption"])
            self.assertFalse(photo.call_args.kwargs["link"])

    def test_update_and_details(self):
        brain._apply_order_edit("tgb:111", self.city, self.a, "адрес", "Тестовая 3")
        self.assertIn("🔔", self.click("cards:page:0")["text"])
        msg = self.click(f"cards:detail:{self.a}")
        self.assertIn("Тестовая 3", msg["text"])
        self.assertIn("Новый адрес", msg["text"])
        self.assertEqual(msg["reply_markup"]["inline_keyboard"][0][0]["callback_data"], f"chk:ok:{self.a}")
        self.assertNotIn("Новый адрес", self.click(f"cards:detail:{self.b}")["text"])

    def test_reject_stale_wrong_city_and_nonstaff(self):
        for oid in (self.hidden, 999999):
            self.assertIn("недоступен", self.click(f"cards:reply:{oid}")["text"])
        with patch.object(tg.config, "is_staff", return_value=False):
            self.assertEqual(self.click(f"cards:detail:{self.a}")["text"], "Нет доступа")
