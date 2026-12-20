"""Карточки флориста. Только SQLite в памяти и заглушки Telegram."""
import datetime
import os
import unittest
from unittest.mock import patch, Mock

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain, db, telegram_bot as tg


class Cards(unittest.TestCase):
    def test_group_jump_uses_only_local_original(self):
        chat=-1001234567890
        db.link_staff_message(chat,123,"tgb:111")
        db.set_setting(f"orderref:{self.a}:{chat}","123")
        self.addCleanup(db.del_setting,f"orderref:{self.a}:{chat}")
        with patch.object(tg.config,"TELEGRAM_ORDERS_CHAT",str(chat)):
            rows=self.menu(tg.TODAY_BTN,chat)["reply_markup"]["inline_keyboard"]
            rose=next(row[0] for row in rows if "Роза" in row[0]["text"])
            self.assertEqual(rose["url"],"https://t.me/c/1234567890/123")
            db.link_staff_message(chat,123,"tgb:222")
            self.assertNotIn("https://t.me/c/",str(self.menu(tg.TODAY_BTN,chat)))

    def test_same_client_two_orders_distinct_previews(self):
        second=self.order("tgb:111","Лилия","dd")
        for oid,mid in ((self.a,120),(second,121)):
            db.link_staff_message(71,mid,"tgb:111")
            db.set_setting(f"orderref:{oid}:71",str(mid))
            self.addCleanup(db.del_setting,f"orderref:{oid}:71")
        for oid,mid in ((self.a,120),(second,121)):
            self.assertEqual(self.click(f"cards:detail:{oid}")["reply_parameters"]["message_id"],mid)

    def test_queue_pages(self):
        for i in range(7):
            self.order("tgb:222",f"Букет {i}","aa")
        first=self.menu(tg.TODAY_BTN)
        self.assertIn("cards:orders:1",str(first))
        page=self.click("cards:orders:1")
        self.assertEqual(self.api.call_args.args[0],"editMessageText")
        self.assertIn("Роза",str(page))
        self.assertNotIn("Букет 6",str(page))
        self.assertNotIn("Чужой",str(page))

    def test_request_rechecks_city(self):
        self.waiting()
        rows=self.menu(tg.HUMAN_BTN)["reply_markup"]["inline_keyboard"]
        data=next(r[0]["callback_data"] for r in rows if "Аня" in r[0]["text"])
        with patch.object(tg,"staff_city",return_value=self.other):
            self.assertIn("недоступ",self.click(data)["text"])
        with patch.object(tg.config,"is_staff",return_value=False):
            self.assertEqual(self.click(data)["text"],"Нет доступа")
    def menu(self,button,chat=71):
        tg._handle({"text":button,"chat":{"id":chat},"from":{"id":71}},Mock())
        return self.api.call_args.kwargs

    def waiting(self):
        client="tgb:wait_test"
        db.set_city(client,self.city)
        db.set_setting("tgname:"+client,"Аня @example")
        for key in ("await","awaitmsgs","tgname"):
            self.addCleanup(db.del_setting,key+":"+client)
        with patch.object(tg,"staff_chats",return_value=["71"]):
            tg.notify_staff_wait(client,"Нужна помощь с заказом")
        return client

    def test_wait_button_tracks_exact_request(self):
        client=self.waiting()
        msg=self.menu(tg.HUMAN_BTN+" (1)")
        button=next(r[0] for r in msg["reply_markup"]["inline_keyboard"] if "Аня" in r[0]["text"])
        self.api.return_value={"message_id":948}
        opened=self.click(button["callback_data"])
        self.assertIn("помощь",opened["text"])
        self.assertEqual(opened["reply_parameters"]["message_id"],931)
        self.assertEqual(db.client_for_staff_message(71,948),client)
        self.assertTrue(db.get_setting("await:"+client))
        db.del_setting("await:"+client)
        self.assertIn("недоступ",self.click(button["callback_data"])["text"])

    def test_photo_queue_opens_copy(self):
        client="tgb:pic_test"
        db.set_city(client,self.city)
        with patch.object(tg,"staff_chats",return_value=["71"]):
            qid=app._avail_request(client,"photo-test","Букет",{"q":"Есть такой?"})
        self.addCleanup(db.del_setting,f"phq:{qid}")
        self.addCleanup(db.del_setting,f"phref:{qid}:71")
        msg=self.menu(tg.HUMAN_BTN)
        btn=next(row[0] for row in msg["reply_markup"]["inline_keyboard"] if row[0].get("callback_data")==f"cards:picture:{qid}")
        opened=self.click(btn["callback_data"])
        self.assertEqual(self.api.call_args.args[0],"copyMessage")
        self.assertEqual(opened["message_id"],931)
        self.assertEqual(opened["reply_markup"]["inline_keyboard"][0][0]["callback_data"],f"ph:ok:{qid}")

    def test_unanswered_button_and_closed_request(self):
        db.set_setting(f"oawait:{self.a}","tgb:111")
        self.addCleanup(db.del_setting,f"oawait:{self.a}")
        msg=self.menu(tg.NOANSWER_BTN)
        data=f"cards:unread:{self.a}"
        self.assertIn(data,str(msg["reply_markup"]))
        self.assertNotIn("Чужой",str(msg))
        self.assertIn("Роза",self.click(data)["text"])
        db.del_setting(f"oawait:{self.a}")
        self.assertIn("недоступ",self.click(data)["text"])

    def test_today_opens_order_in_one_tap(self):
        rows=self.menu(tg.TODAY_BTN)["reply_markup"]["inline_keyboard"]
        btn=next(r[0] for r in rows if "Роза" in r[0]["text"])
        self.assertNotIn("Чужой",str(rows))
        self.assertIn("Роза",self.click(btn["callback_data"])["text"])
        self.assertNotIn("Ирис",self.click(btn["callback_data"])["text"])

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
