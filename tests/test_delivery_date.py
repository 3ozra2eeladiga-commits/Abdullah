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

    def test_late_today_shops(self):
        b.datetime.datetime.now.return_value = b.datetime.datetime(2026,12,20,21,37,tzinfo=b._MSK)
        db.set_city(self.c,"Пятигорск")
        db.add_message(self.c,"assistant","Отлично, Пятигорск 🌸 "+b.DATE_ONLY_Q)
        db.set_setting("lastq:"+self.c,b.DATE_ONLY_Q)
        result = self.say("Сегодня")
        for word in ("не успеть","22:00","Орджоникидзе","Украинская"):
            self.assertIn(word,result)
        self.assertFalse(b._is_pickup(self.c))
        self.assertIn("флорист",self.say("2").lower())
        self.assertTrue(b._is_pickup(self.c))
        self.assertIn("Украинская",db.get_setting("pickup_shop:"+self.c))

    def test_pt_city(self):
        db.add_message(self.c,"assistant","Подскажите город и дату, я сразу пришлю варианты ❤️\n1 — Пятигорск")
        self.assertIn("Пятигорск", self.say("Пт"))
        self.assertIn("пятницу", b._last_bot_text(self.c,""))
        self.assertFalse(db.get_city(self.c))
        self.say("Да")
        self.assertEqual(db.get_city(self.c),"Пятигорск")

    def test_pt_day(self):
        db.add_message(self.c,"assistant",b.SHORT_CITY)
        self.assertIn("пятницу", self.say("ПТ."))
        self.assertIn("город",self.say("Пятницу"))
        self.assertFalse(db.get_city(self.c))

    def test_greeting(self):
        db.add_message(self.c, "assistant", b.SHORT_CITY)
        self.assertIn("Шалом!", self.say("Шалом"))
        self.say("1")
        self.assertEqual(db.get_city(self.c), "Пятигорск")

    def test_invalid_february(self):
        self.prepare()
        self.assertIn("феврале", self.say("31 февраля в 12"))
        self.assertFalse(db.get_setting("winq:"+self.c))

    def test_closing_explained(self):
        self.prepare("Доставка сегодня")
        self.assertIn("работаем до 22:00",self.say("Сегодня к 22:30"))
        self.assertEqual(db.get_setting("winq:"+self.c),"с 21:00 до 22:00")

    def test_clipped_window(self):
        self.prepare()
        result = self.say("Завтра с 21 до 23")
        self.assertIn("работаем до 22:00",result)
        self.assertIn("с 21:00 до 22:00",result)

    def test_ambiguous_morning(self):
        self.prepare()
        self.assertIn("21:00",self.say("В девять"))

    def test_deadline_words(self):
        self.prepare()
        self.assertIn("14:00", self.say("Не позже двух"))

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

    def test_short_interval_requires_consent(self):
        self.prepare("Доставка завтра")
        reply = self.say("с 12 до 12:30")
        self.assertIn("один час", reply)
        self.assertIn("с 12:00 до 13:00", reply)
        self.assertFalse(db.get_setting("winok:"+self.c))
        self.say("да")
        self.assertEqual(db.get_setting("winok:"+self.c), "с 12:00 до 13:00")

    def test_short_interval_at_closing_can_be_declined(self):
        self.prepare("Доставка завтра")
        self.assertIn("с 21:00 до 22:00", self.say("с 21:40 до 22:00"))
        self.say("2")
        self.assertFalse(db.get_setting("winq:"+self.c))
        self.assertFalse(db.get_setting("winok:"+self.c))

    def test_short_interval_not_backdated(self):
        self.prepare("Доставка сегодня")
        self.assertIn("с 18:10 до 19:10", self.say("с 18:10 до 18:30"))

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


class PickupDate(unittest.TestCase):
    def setUp(self):
        self.c = "tg:pickup_" + self._testMethodName
        now = b.datetime.datetime(2026, 12, 20, 18, 15, tzinfo=b._MSK)
        clock = self.enterContext(patch.object(b.datetime, "datetime", wraps=b.datetime.datetime))
        clock.now.return_value = now
        self.enterContext(patch.object(b.llm, "complete", return_value="Открытку добавим?"))
        db.set_city(self.c, "Пятигорск")
        db.add_message(self.c, "user", "Самовывоз")
        db.add_message(self.c, "assistant", b.PICKUP_Q_HEAD)
        db.set_setting("lastq:"+self.c, b.PICKUP_Q_HEAD)

    def say(self, text):
        return b.respond(self.c, text).text

    def test_pickup_privacy_after_summary(self):
        order = {"получение":"самовывоз","заказчик":"Анна"}
        db.set_pending_order(self.c, order)
        reply = self.say("Не хочу чтобы узнали моё имя")
        self.assertIn("забираете сами", reply)
        self.assertNotIn("Анна",reply)
        self.assertNotIn("пришлю итог",reply)
        self.assertEqual(order, db.get_pending_order(self.c))

    def test_close_soon(self):
        b.datetime.datetime.now.return_value = b.datetime.datetime(2026,12,20,21,24,tzinfo=b._MSK)
        self.assertIn("до 22:00",self.say("1"))

    def test_closed(self):
        b.datetime.datetime.now.return_value = b.datetime.datetime(2026,12,20,22,0,tzinfo=b._MSK)
        self.assertIn("закрыт",self.say("2"))

    def test_shop_first(self):
        reply = self.say("1")
        self.assertIn("Орджоникидзе", db.get_setting("pickup_shop:"+self.c))
        self.assertIn("дату", reply)
        self.assertIn("времени", reply)

    def test_past_without_date(self):
        self.say("1")
        reply = self.say("9:30")
        self.assertIn("09:30 уже прошло", reply)
        self.assertIn("дату", reply)
        self.assertNotIn("открытку", reply.lower())
        self.assertIn("позднее", self.say("сегодня"))
        self.assertNotIn("прошло", self.say("19:30"))

    def test_future_without_date(self):
        self.say("2")
        reply = self.say("19:30")
        self.assertIn("дату", reply)
        self.assertNotIn("прошло", reply)

    def test_tomorrow(self):
        self.say("1")
        reply = self.say("завтра в 9:30")
        self.assertNotIn("прошло", reply)
        self.assertNotIn("дату", reply)
        self.assertNotIn("интервал", reply)

    def test_followup_date_and_summary(self):
        self.say("1")
        self.say("9:30")
        self.assertIn("прошло", self.say("9:30"))
        self.assertNotIn("прошло", self.say("завтра"))
        order = b._apply_client_state({"получение": "самовывоз"}, self.c, "Пятигорск")
        self.assertEqual(order["дата"], "завтра")
        self.assertEqual(order["время"], "09:30")
        self.assertIn("Орджоникидзе", order["адрес"])

    def test_shop_hours(self):
        self.say("2")
        self.assertIn("08:00", self.say("завтра в 07:30"))
        self.assertNotIn("доступен с", self.say("08:00"))

    def test_first_shop_opens_earlier(self):
        self.say("1")
        self.assertNotIn("доступен с", self.say("завтра в 07:30"))

    def test_date_changed(self):
        self.say("2")
        self.say("завтра в 09:30")
        self.assertIn("прошло", self.say("нет, сегодня"))
        self.say("19:30")
        order = b._apply_client_state({"получение": "самовывоз"}, self.c, "Пятигорск")
        self.assertEqual((order["дата"], order["время"]), ("сегодня", "19:30"))

    def test_evening(self):
        self.say("1")
        reply = self.say("сегодня в 9 вечера")
        self.assertNotIn("прошло", reply)
        order = b._apply_client_state({"получение": "самовывоз"}, self.c, "Пятигорск")
        self.assertEqual(order["время"], "21:00")

    def test_switch_from_delivery(self):
        db.add_message(self.c, "user", "Доставка завтра с 12 до 13")
        db.add_message(self.c, "user", "Нет, самовывоз")
        self.assertIn("времени", self.say("1"))
        order = b._apply_client_state({"получение": "самовывоз"}, self.c, "Пятигорск")
        self.assertFalse(order.get("время"))

    def test_both_modes_in_both_cities(self):
        for city in ("Пятигорск", "Минеральные Воды"):
            for mode in ("самовывоз", "доставка"):
                for day in ("", "сегодня", "завтра"):
                    for clock in ("9:30", "в 9", "в 9 утра", "в 9 вечера", "в 9:30 вечера"):
                        with self.subTest(city=city, mode=mode, day=day, clock=clock):
                            c = f"tg:matrix_{city}_{mode}_{day}_{clock}"
                            db.set_city(c, city)
                            db.add_message(c, "user", mode)
                            db.add_message(c, "assistant", b.PICKUP_TIME_Q if mode == "самовывоз" else b.TIME_Q)
                            reply = b.respond(c, (day + " " + clock).strip())
                            text = reply.text.lower()
                            evening = "вечера" in clock
                            if not day:
                                self.assertIn("дату", text)
                            if day != "завтра" and not evening:
                                self.assertIn("прошло", text)
                            else:
                                self.assertNotIn("прошло", text)
                            if not day or (day == "сегодня" and not evening):
                                self.assertNotIn("открытку", text)
                                self.assertFalse(reply.order)
                                self.assertFalse(db.get_setting("winq:"+c))
                            elif mode == "доставка":
                                self.assertIn("предлагаю доставку", text)
                            else:
                                self.assertNotIn("интервал", text)

    def test_pending_order_survives_shop_choice(self):
        db.set_pending_order(self.c, {"получение": "самовывоз", "город": "Пятигорск",
                                      "товары": [{"название": "Роза", "кол-во": 40}]})
        self.assertIn("дату", self.say("2"))
        order = db.get_pending_order(self.c)
        self.assertEqual(order["товары"][0]["кол-во"], 40)
        self.assertIn("Украинская", order["адрес"])
        self.assertIn("прошло", self.say("9:30"))
