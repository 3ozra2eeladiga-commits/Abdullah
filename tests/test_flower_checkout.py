"""Оформление без внешних запросов. История и заказы живут только в памяти."""
import os
import json
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain as b, db

CITY = "Пятигорск"


class Checkout(unittest.TestCase):
    def setUp(self):
        self.c = "tgb:" + self._testMethodName
        db.set_city(self.c, CITY)
        self.order = {"товары": [{"название": "Букет тестовый", "цена_за_шт": 2000, "кол-во": 1, "сумма": 2000}],
                      "получение": "доставка", "город": CITY, "дата": "завтра", "время": "15:00",
                      "адрес": "ул. Ленина, 10", "заказчик": "Анна, 89000000001", "получатель": "Мария, 89000000002",
                      "открытка": "нет", "сумма_товаров": 2000}
        self.msgs = ["Добрый вечер", "Доставка завтра", "Анна 89000000001, Мария 89000000002",
                     "ул. Ленина, 10", "без открытки"]
        for t in self.msgs:
            db.add_message(self.c, "user", t)
        db.add_message(self.c, "assistant", b.TIME_Q)
        for key, val in (("chosen","abc123"), ("nocard","1"), ("lastq", b.TIME_Q)):
            db.set_setting(key + ":" + self.c, val)
        db.set_setting("contacts:" + self.c, json.dumps({"me_name":"Анна", "me_phone":"89000000001",
                                                       "to_name":"Мария", "to_phone":"89000000002"}))
        self.ai = self.mock(b.llm, "complete", return_value="[ЗАКАЗ]" + json.dumps(self.order, ensure_ascii=False) + "[/ЗАКАЗ]")
        self.api = self.mock(app.telegram_bot, "call", return_value={"message_id": 1})
        self.staff = self.mock(app.telegram_bot, "notify_staff_order")
        self.mock(app.telegram_bot, "ring")
        self.mock(app.threading, "Timer")

    def mock(self, obj, name, **kwargs):
        p = patch.object(obj, name, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def say(self, text):
        self.api.reset_mock()
        app.deliver(self.c, text)
        return "\n".join(x.kwargs["text"] for x in self.api.call_args_list if x.args[0]=="sendMessage")

    def test_false_hours(self):
        for phrase in ("Добрый вечер", "Доброе утро", "вечером", "утром", "обед", "в 1 подъезд",
                       "в 1-й подъезд", "к 8 марта", "на 2 тысячи", "к 08.03", "в 8 900 000 00 00",
                       "на 2000р", "в 3 квартиру", "Текст открытки: жду с 18 до 20"):
            t = b._fix_time_answer(self.c, phrase, b.TIME_Q)
            msgs = self.msgs + [t]
            with self.subTest(phrase=phrase):
                self.assertFalse(b._latest_time(msgs))
                self.assertNotIn("time", b._known_keys(msgs, CITY, self.order))
                self.assertEqual(b._next_question(msgs, CITY, self.order), b.TIME_Q)
                self.assertEqual(b._order_missing(self.order, "\n".join(msgs)), b.TIME_Q)

    def test_fabricated_window(self):
        self.order["время"] = "с 14:00 до 15:00"
        self.assertEqual(b._order_missing(self.order, "\n".join(self.msgs)), b.TIME_Q)
        b._apply_client_state(self.order, self.c, CITY)
        self.assertFalse(self.order["время"])
        self.assertFalse(db.get_setting("asap:" + self.c))

    def test_today_does_not_mean_urgent(self):
        db.set_setting("lastq:" + self.c, b.DATE_Q)
        self.say("сегодня")
        self.assertFalse(db.get_setting("asap:" + self.c))
        self.assertFalse(db.get_setting("summary_sent:" + self.c))

    def test_form(self):
        q = b._next_question(["Доброе утро", "Доставка завтра"], CITY)
        self.assertIn("4. Адрес", q)
        self.assertIn("5. Интервал", q)
        db.set_setting("lastq:" + self.c, q)
        text = self.say("1. Анна 2. 89000000001 3. Мария 89000000002 4. ул. Ленина 10 5. с 10 до 14")
        self.assertIn("с 10:00 до 14:00", text)

    def test_approval_and_revision(self):
        self.assertIn(b.TIME_Q, self.say("в 1 подъезд"))
        self.assertIn(b.TIME_Q, self.say("вечером"))
        self.assertIn("с 21:00 до 22:00", self.say("к 22:00"))
        self.assertFalse(db.get_setting("summary_sent:" + self.c))
        self.assertIn("Всё верно?", self.say("1"))
        self.say("нет")
        self.assertIn("с 10:00 до 14:00", self.say("с 10 до 14"))
        self.staff.assert_not_called()
        self.assertIn("Номер заказа", self.say("Да, всё верно"))
        self.staff.assert_called_once()
        self.assertIn("с 10:00 до 14:00", self.staff.call_args.args[2])
        self.assertNotIn("21:00", self.staff.call_args.args[2])
        self.say("да")
        self.staff.assert_called_once()

    def test_failed_summary(self):
        self.api.return_value = None
        self.say("с 20 до 22")
        self.assertFalse(db.get_setting("summary_sent:" + self.c))
        self.api.return_value = {"message_id": 1}
        self.say("да")
        self.staff.assert_not_called()
        self.assertIn("с 20:00 до 22:00", self.say("повторить итог"))
        self.say("да")
        self.staff.assert_called_once()

    def test_incomplete_block(self):
        self.mock(b, "respond", return_value=b.Reply(order=self.order, text="Заказ принят"))
        with patch.object(db, "save_order") as save:
            self.assertIn(b.TIME_Q, self.say("да"))
            save.assert_not_called()
        self.staff.assert_not_called()
        self.assertTrue(db.get_setting("chosen:" + self.c))

    def test_yes_with_change(self):
        self.say("с 20 до 22")
        self.say("Да, но с 10 до 14")
        self.staff.assert_not_called()

    def test_pickup(self):
        self.order.update(получение="самовывоз", адрес="Орджоникидзе, 2", _магазин_выбран=True)
        self.assertIsNone(b._order_missing(self.order, "\n".join(self.msgs + ["Самовывоз к 15:00"])))
        self.assertTrue(app._order_ready(self.order))

    def test_exceptions(self):
        for key in ("notime", "asap"):
            db.set_setting(key + ":" + self.c, "1")
            order = b._apply_client_state(self.order.copy(), self.c, CITY)
            self.assertTrue(app._order_ready(order))
            self.assertIn("у получателя" if key == "notime" else "после оплаты", b._order_summary(order))
            db.del_setting(key + ":" + self.c)

    def test_freshness(self):
        item = {"code": "abc123", "title": "Букет тестовый", "price": 2000, "images": ["test"]}
        with patch.dict(b.catalog.get_city(CITY).by_code, {"abc123": item}):
            reply = b.respond(self.c, "Он свежий?")
        self.assertIn(b.TIME_Q, reply.text)
        self.assertIn("флорист", reply.text)

    def test_missing_contact_name(self):
        self.order.update(время="с 20:00 до 22:00", получатель="89000000002")
        self.assertIn("зовут получателя", b._order_missing(self.order, "\n".join(self.msgs + ["с 20 до 22"])))

    def test_changed_interval_after_side_question(self):
        self.say("к 22:00")
        self.ai.return_value = "Состав уточнит флорист."
        self.say("А какой состав?")
        self.say("да")
        self.staff.assert_not_called()
        self.assertFalse(db.get_setting("summary_sent:"+self.c))

    def test_failed_chunk(self):
        self.api.side_effect = [{"message_id": 1}, None]
        self.assertFalse(app.telegram_bot.send_client(self.c, "а" * 4100))

    def test_unavailable_hours(self):
        self.order.update(время="с 20:00 до 22:00", город="Минеральные Воды")
        self.assertFalse(app._order_ready(self.order))

    def test_single_phone_is_not_two(self):
        msgs = ["Доставка завтра", "Анна 89000000001", "ул. Ленина 10", "с 20 до 22"]
        self.assertIn("получателя", b._next_question(msgs, CITY, {"заказчик":"Анна 89000000001"}))

    def test_summary_timeout(self):
        self.api.side_effect = [TimeoutError(), {"message_id": 1}]
        self.assertIn("повторить итог", self.say("с 20 до 22"))
        self.assertFalse(db.get_setting("summary_sent:"+self.c))
        self.staff.assert_not_called()

    def test_confirm_urgent(self):
        db.add_message(self.c,"user","Доставка сегодня")
        db.set_setting("winq:"+self.c,"с 18:30 до 19:30")
        db.set_setting("lastq:"+self.c,"Предлагаю доставку с 18:30 до 19:30 🌸 Подойдёт?")
        self.say("А быстрее можно?")
        self.assertIn("как можно скорее",self.say("1"))
        self.assertTrue(db.get_setting("asap:"+self.c))
        self.assertFalse(db.get_setting("winq:"+self.c))
        self.staff.assert_not_called()

    def test_earlier_request(self):
        db.add_message(self.c,"user","Доставка сегодня")
        db.set_setting("winq:"+self.c,"с 18:30 до 19:30")
        db.set_setting("lastq:"+self.c,"Предлагаю доставку с 18:30 до 19:30 🌸 Подойдёт?")
        answer = self.say("А быстрее можно?")
        self.assertIn("Постараемся доставить как можно раньше",answer)
        self.assertNotIn("через час",answer)
        self.assertNotIn("18:30",answer)
        self.assertIn("другой удобный интервал",self.say("2"))
        self.assertFalse(db.get_setting("winq:"+self.c))

    def test_urgent_hour_in_both_cities(self):
        self.assertNotIn("через час", b.URGENT_TIME)
        self.assertEqual(b.URGENT_MIN_HOURS, 1)
        for city, close in ((CITY, 22), ("Минеральные Воды", 20)):
            now = b.datetime.datetime(2026, 12, 19, close - 2, 30, tzinfo=b._MSK)
            with patch.object(b.datetime, "datetime", wraps=b.datetime.datetime) as clock:
                clock.now.return_value = now
                self.assertEqual(b._last_slot_today(city), now + b.datetime.timedelta(hours=1))
                clock.now.return_value = now + b.datetime.timedelta(minutes=30)
                self.assertEqual(b._last_slot_today(city).hour, close)
                clock.now.return_value = now + b.datetime.timedelta(minutes=31)
                self.assertIsNone(b._last_slot_today(city))
                self.assertIsNotNone(b._last_slot_today(city, pickup=True))

