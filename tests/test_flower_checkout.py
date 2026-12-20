"""Оформление без внешних запросов. История и заказы живут только в памяти."""
import os
import json
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain as b, db

CITY = "Пятигорск"


class Checkout(unittest.TestCase):
    def test_draft_write_failure_asks_to_repeat(self):
        import sqlite3
        original=db.set_setting
        def fail_write(key,value):
            if key=="draft:"+self.c:
                raise sqlite3.OperationalError("test draft failure")
            return original(key,value)
        with patch.object(db,"set_setting",side_effect=fail_write),patch.object(app,"_send_text") as send,patch.object(app.telegram_bot,"notify_staff"):
            app.deliver(self.c,"ул. Весенняя, 15")
        self.assertIn("не сохрани",send.call_args.args[1].lower())
        self.assertIn("повторите",send.call_args.args[1].lower())
        self.staff.assert_not_called()
        self.assertFalse(db.get_setting("addr_base:"+self.c))

    def test_later_is_not_confirmation(self):
        self.order["время"]="с 14:00 до 15:00"
        db.add_message(self.c,"user","Завтра с 14 до 15")
        db.set_setting("lastq:"+self.c,b._order_summary(self.order))
        db.set_pending_order(self.c,self.order)
        db.add_message(self.c,"assistant",b._order_summary(self.order))
        r=b.respond(self.c,"Да, но позже")
        self.assertFalse(r.order)
        self.assertRegex(r.text.lower(),"время|интервал|во сколько")
        self.assertEqual(db.get_pending_order(self.c),self.order)

    def test_card_exception_needs_clarification(self):
        self.order["время"]="с 14:00 до 15:00"
        db.add_message(self.c,"user","Завтра с 14 до 15")
        db.del_setting("nocard:"+self.c)
        self.order["товары"].append({"название":"Открытка","сумма":100,"кол-во":1})
        self.order.update(открытка="Поздравляю",сумма_товаров=2100)
        db.set_setting("cardtext:"+self.c,"Поздравляю")
        db.set_setting("lastq:"+self.c,b._order_summary(self.order))
        db.set_pending_order(self.c,self.order)
        db.add_message(self.c,"assistant",b._order_summary(self.order))
        r=b.respond(self.c,"Нет, кроме открытки")
        self.assertIn("Оставляем только открытку или убираем её?",r.text)
        self.assertEqual(db.get_pending_order(self.c),self.order)
        self.assertFalse(r.order)

    def test_cancel_word_in_card(self):
        db.set_pending_order(self.c,self.order)
        db.set_setting("cardstep:"+self.c,"ask")
        t="Давай отменим все планы и улетим ❤️"
        r=b.respond(self.c,t)
        self.assertIn(t,r.text)
        self.assertEqual(db.get_setting("cardstep:"+self.c),"confirm:"+t)
        self.assertEqual(db.get_pending_order(self.c),self.order)
        self.assertFalse(r.order)
        self.assertFalse(r.staff_note)

    def test_timeout_offers_florist(self):
        with patch.object(b,"respond",side_effect=TimeoutError),patch.object(app,"_send_text") as send,patch.object(app.telegram_bot,"notify_staff"):
            app.deliver(self.c,"Можно уточнить?")
        self.assertIn("флорист",send.call_args.args[1].lower())
        self.assertEqual(db.get_setting("lastq:"+self.c),b.TIME_Q)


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

    def test_old_quoted_summary_does_not_confirm(self):
        old = self.say("с 20 до 22")
        self.assertIn("Всё верно?",old)
        self.say("нет")
        recent = self.say("с 10 до 14")
        self.assertIn("с 10:00 до 14:00",recent)
        self.api.reset_mock()
        app.deliver(self.c,"Да, всё верно",quote=old)
        self.staff.assert_not_called()
        text = "\n".join(x.kwargs["text"] for x in self.api.call_args_list if x.args[0]=="sendMessage")
        self.assertIn("с 10:00 до 14:00",text)
        self.assertIn("Всё верно?",text)
        self.assertTrue(db.get_pending_order(self.c))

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

    def test_evening_dispatch(self):
        client = self.c + "_roses"
        db.set_city(client, CITY)
        db.set_setting("chosen:" + client, "abc123")
        db.add_message(client, "user", "25 роз")
        db.add_message(client, "assistant", b.WAY_Q)
        db.set_setting("lastq:" + client, b.WAY_Q)
        now = b.datetime.datetime(2026, 12, 19, 21, 6, tzinfo=b._MSK)
        with patch.object(b.datetime, "datetime", wraps=b.datetime.datetime) as clock:
            clock.now.return_value = now
            with patch.object(b.llm, "complete", return_value=b.DATE_Q):
                b.respond(client, "1")
            result = b.respond(client, "Сегодня в ближайшее время")
            self.assertEqual(result.text, "Постараемся доставить сегодня как можно быстрее 🌸\n\n"
                             "Подскажите, пожалуйста, адрес доставки. И оставайтесь на связи — "
                             "скоро закрываемся, хочется успеть отправить ваш букет сегодня ❤️")
            self.assertTrue(db.get_setting("asap:" + client))
            self.assertFalse(result.order)
            self.assertFalse(b._last_slot_today(CITY))
            db.add_message(client, "user", "ул. Ленина, 10")
            order = b._apply_client_state(self.order, client, CITY)
            self.assertIsNone(b._order_missing(order, "\n".join(self.msgs + ["Сегодня срочно"])))
            self.assertEqual(order["дата"], "сегодня")
            self.assertNotIn("завтра", b.respond(client, "Сегодня срочно").text.lower())
        self.staff.assert_not_called()

    def test_dispatch_cutoff(self):
        for city, close in ((CITY, 22), ("Минеральные Воды", 20)):
            now = b.datetime.datetime(2026, 12, 19, close-1, 30, tzinfo=b._MSK)
            with patch.object(b.datetime, "datetime", wraps=b.datetime.datetime) as clock:
                clock.now.return_value = now
                self.assertFalse(b._too_late_today_msg("Сегодня срочно", city))
                for minute in (1, 30):
                    clock.now.return_value = now + b.datetime.timedelta(minutes=minute)
                    self.assertIn("Завтра", b._too_late_today_msg("Сегодня срочно", city))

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
        now = b.datetime.datetime(2026, 12, 19, 18, 0, tzinfo=b._MSK)
        with patch.object(b.datetime, "datetime", wraps=b.datetime.datetime) as clock:
            clock.now.return_value = now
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

    def test_recipient_address(self):
        db.add_message(self.c,"assistant",b.ADDRESS_Q)
        db.set_setting("lastq:"+self.c,b.ADDRESS_Q)
        r=b.respond(self.c,"Уточнить у получателя")
        self.assertIn("Адрес узнаем у получателя",r.text)
        self.assertTrue(db.get_setting("noaddr:"+self.c))
        self.assertFalse(db.get_setting("notime:"+self.c))

    def test_shop_aliases(self):
        shops=b._pickup_shops(CITY)
        self.assertIn("Украинская",b._shop_in("на Квартале",shops)[0])
        self.assertIn("Орджоникидзе",b._shop_in("на Ромашке",shops)[0])

    def test_selected_pickup_shop_hours(self):
        org = "Пятигорск, ул. Орджоникидзе, 2"
        ukr = "Пятигорск, ул. Украинская, 47"
        self.assertFalse(b._closed_hours_msg(7, CITY, "к 07:30", True, org))
        self.assertIn("08:00", b._closed_hours_msg(7, CITY, "к 07:30", True, ukr))
        self.assertIn("08:00", b._closed_hours_msg(7, CITY, "к 07:30"))
        self.order.update(получение="самовывоз", адрес=org, время="07:30", _магазин_выбран=True)
        self.assertIsNone(b._order_missing(self.order, "\n".join(self.msgs + ["Самовывоз к 07:30"])))
        self.order["адрес"] = ukr
        self.assertIn("08:00", b._order_missing(self.order, "\n".join(self.msgs + ["Самовывоз к 07:30"])))
        now = b.datetime.datetime(2026, 12, 19, 21, 40, tzinfo=b._MSK)
        with patch.object(b.datetime, "datetime", wraps=b.datetime.datetime) as clock:
            clock.now.return_value = now
            self.assertIn("07:30", b._too_late_today_msg("сегодня срочно", CITY, True, org))

    def test_bouquet_only(self):
        db.del_setting("nocard:"+self.c)
        db.add_message(self.c,"assistant","Открытку добавим?")
        r=b.respond(self.c,"Только букет, пожалуйста")
        self.assertTrue(db.get_setting("nocard:"+self.c))
        self.assertNotIn("Открытку добавим",r.text)

    def test_remove_card_summary(self):
        db.add_message(self.c,"user","завтра с 14 до 15")
        self.order["время"]="с 14:00 до 15:00"
        db.del_setting("nocard:"+self.c)
        self.order["товары"].append({"название":"Открытка","сумма":100,"кол-во":1})
        self.order.update(открытка="Поздравляю",сумма_товаров=2100)
        db.set_setting("cardtext:"+self.c,"Поздравляю")
        db.set_pending_order(self.c,self.order)
        db.add_message(self.c,"assistant",b._order_summary(self.order))
        r=b.respond(self.c,"Уберите открытку")
        self.assertIn("2 000 ₽",r.text)
        self.assertTrue(r.text.endswith(b._order_summary(db.get_pending_order(self.c))))
        o=db.get_pending_order(self.c)
        self.assertEqual(o["сумма_товаров"],2000)
        self.assertNotIn("Поздравляю",app._format_order(1,self.c,b.Reply(order=o)))
        self.assertNotIn("Поздравляю",r.text)

    def test_pack_totals(self):
        self.order["время"]="с 14:00 до 15:00"
        self.order["_открытка_подтверждена"]=True
        with patch.object(b,"_pieces_total",return_value=2000):
            q=b._order_missing(self.order," ".join(self.msgs)+" с 14 до 15")
            self.assertIn("2 000 ₽",q)
            self.assertIn("2 240 ₽",q)

    def test_courier_block(self):
        db.set_setting("call_before:"+self.c,"1")
        o=b._apply_client_state(self.order,self.c,CITY)
        self.assertIn("\n\nПожелания курьеру\nПозвонить перед выездом\n\n",b._order_summary(o))
        self.assertNotIn("курьеру",b._order_summary(dict(o,получение="самовывоз")))

    def test_delivery_data_disappears_after_switch_to_pickup(self):
        db.set_setting("fare_quote:" + self.c, json.dumps({"city": CITY, "place": "Юца", "price": 1500}))
        db.set_setting("delivq:" + self.c, "Юца")
        db.set_setting("pickup_shop:" + self.c, "Пятигорск, ул. Орджоникидзе, 2")
        db.add_message(self.c, "user", "Нет, самовывоз")
        order = b._apply_client_state(dict(self.order, получение="самовывоз"), self.c, CITY)
        summary = b._order_summary(order)
        self.assertNotIn("_расчёт_доставки", order)
        self.assertNotIn("_цена_доставки_вопрос", order)
        self.assertNotIn("ул. Ленина", summary)
        self.assertNotIn("1 500", summary)
        self.assertIn("Орджоникидзе", summary)

    def test_card_text_keeps_line_breaks_and_emoji(self):
        text = "С днём рождения! 🎉\nБудь счастлив ❤️"
        db.set_setting("cardstep:" + self.c, "ask")
        reply = b.respond(self.c, text)
        self.assertIn(text, reply.text)
        self.assertEqual(db.get_setting("cardstep:" + self.c), "confirm:" + text)

    def test_resume_continues_from_first_missing_field(self):
        db.set_setting("chosen:" + self.c, "abc123")
        db.set_setting("lastq:" + self.c, "Старый вопрос")
        db.pause(self.c, 1)
        status = app.on_resume(self.c)
        sent = "\n".join(x.kwargs["text"] for x in self.api.call_args_list if x.args[0] == "sendMessage")
        self.assertIn("продолжил оформление", status)
        self.assertIn("Продолжим оформление", sent)
        self.assertIn(db.get_setting("lastq:" + self.c), sent)

    def test_delivered_button_does_not_repeat_review_request(self):
        oid = db.save_order(self.c, self.order)
        first = app.on_delivered(oid, "delivered")
        calls = self.api.call_count
        second = app.on_delivered(oid, "delivered")
        self.assertIn("клиенту написали", first)
        self.assertIn("уже отмечен", second)
        self.assertEqual(self.api.call_count, calls)

    def test_review_digit_is_clarified_when_photo_choice_is_open(self):
        oid = db.save_order(self.c, self.order)
        db.set_setting("review:" + self.c, oid)
        db.set_setting("album_all:" + self.c, "aa,bb,cc")
        db.del_setting("chosen:" + self.c)

        answer = self.say("2")

        self.assertIn("номер фотографии или оценка заказа", answer)
        self.assertEqual(db.get_setting("review:" + self.c), str(oid))
        self.assertFalse(db.get_setting(f"rev:{oid}"))

    def test_ambiguous_review_digit_can_be_confirmed_as_rating(self):
        oid = db.save_order(self.c, self.order)
        db.set_setting("review:" + self.c, oid)
        db.set_setting("album_all:" + self.c, "aa,bb,cc")
        db.del_setting("chosen:" + self.c)
        self.say("2")

        answer = self.say("это оценка")

        self.assertIn("что было не так", answer)
        self.assertEqual(json.loads(db.get_setting(f"rev:{oid}"))["s"], 2)

    def test_ambiguous_review_digit_can_be_confirmed_as_photo(self):
        oid = db.save_order(self.c, self.order)
        db.set_setting("review:" + self.c, oid)
        db.set_setting("album_all:" + self.c, "aa,bb,cc")
        db.del_setting("chosen:" + self.c)
        self.say("2")
        self.ai.return_value = "Вы выбрали фото 2 🌸"

        answer = self.say("это фото")

        self.assertIn("Вы выбрали фото 2", answer)
        self.assertEqual(db.get_setting("review:" + self.c), str(oid))
        self.assertFalse(db.get_setting(f"rev:{oid}"))

    def test_card_removed_before_time(self):
        self.order["товары"].append({"название":"Открытка","сумма":100})
        db.set_pending_order(self.c,self.order)
        r=b.respond(self.c,"Без открытки")
        self.assertIn("2 000 ₽",r.text)
        self.assertIn("интервал",r.text)
        self.assertNotIn("Всё верно?",r.text)

    def test_edit_choices(self):
        self.say("с 20 до 22")
        menu=self.say("нет")
        for label in ("Состав","Адрес","Время","Контакты"):
            self.assertIn(label,menu)
        self.assertIn("интервал",self.say("Время").lower())
        self.staff.assert_not_called()

    def test_edit_mark(self):
        self.say("с 20 до 22")
        self.say("нет")
        result=self.say("с 10 до 14")
        self.assertIn("✎ Доставка завтра с 10:00 до 14:00",result)
        self.assertEqual(result.count("✎"),1)
        self.say("да")
        self.staff.assert_called_once()

    def test_staff_urgency(self):
        self.order["_срочно"]=True
        self.order["время"]="с 18:00 до 19:00"
        ticket=app._format_order(1,self.c,b.Reply(order=self.order))
        self.assertLess(ticket.index("Когда"),ticket.index("ТОВАР"))
        self.assertIn("Как можно раньше",ticket)
        self.assertIn("как можно скорее",ticket)
        self.assertNotIn("18:00",ticket)

    def test_choose_express(self):
        db.set_setting("winq:"+self.c,"с 18:00 до 19:00")
        db.add_message(self.c,"user","Доставка сегодня")
        with patch.object(b,"_last_slot_today",return_value=True):
            result=self.say("Срочная доставка")
        self.assertIn("как можно скорее",result)
        self.assertNotIn("интервал",result.lower())
        self.assertFalse(db.get_setting("winq:"+self.c))
        self.assertTrue(db.get_setting("asap:"+self.c))

    def test_check_number_price(self):
        self.order["_расчёт_доставки"]={"route":"ул. Ленина, 10","amount":1500,"city":CITY}
        oid=db.save_order(self.c,self.order)
        db.set_setting(f"ostatus:{oid}","check")
        with patch.object(app.telegram_bot,"notify_staff_wait"),patch.object(app,"_send_text") as send:
            app.on_check(oid,"ok")
            result=send.call_args.args[1]
            self.assertIn(f"№{db.order_no(oid)}",result)
            self.assertIn(db.order_day(oid),result)
            self.assertIn("1 500 ₽",result)
            app.on_check(oid,"ok")
            send.assert_called_once()

    def test_confirmed_price_guard(self):
        self.order["доставка_цена"]="уточнят"
        self.assertEqual(app._confirmed_delivery(self.order),"")
        self.order["_расчёт_доставки"]={"route":"ул. Ленина, 11","amount":1500,"city":CITY}
        self.assertEqual(app._confirmed_delivery(self.order),"")
        self.order["_расчёт_доставки"]["route"]=self.order["адрес"]
        self.assertEqual(app._confirmed_delivery(dict(self.order,получение="самовывоз")),"")

    def test_normal_after_urgent(self):
        db.set_setting("asap:"+self.c,"1")
        self.assertIn("с 12:00 до 14:00",self.say("завтра с 12 до 14"))
        self.assertFalse(db.get_setting("asap:"+self.c))
        o=db.get_pending_order(self.c)
        ticket=app._format_order(1,self.c,b.Reply(order=o))
        self.assertNotIn("Как можно раньше",ticket)
        self.assertIn("с 12:00 до 14:00",ticket)

    def test_dot_time_tomorrow(self):
        r=b.respond(self.c,"завтра в 15.10")
        self.assertIn("14:40",r.text)
        self.assertIn("15:40",r.text)
        self.assertFalse(r.question)
        self.assertEqual(b._latest_date(["завтра в 15.10"]),"завтра")

    def test_dot_ambiguous(self):
        r=b.respond(self.c,"15.10")
        self.assertIn("15:10",r.text)
        self.assertIn("дат",r.text.lower())
        self.assertFalse(r.question)
        self.assertIn("14:40",b.respond(self.c,"время").text)

    def test_friday(self):
        r=b.respond(self.c,"в следующую пятницу")
        self.assertIn("пятниц",r.text.lower())
        self.assertRegex(r.text,r"\d\d\.\d\d")
        self.assertIn("интервал",r.text.lower())

    def test_far_request(self):
        db.add_message(self.c,"user","Нежные пионы до 4500 рублей")
        date=(b.datetime.datetime.now(b._MSK)+b.datetime.timedelta(days=18)).strftime("%d.%m")
        r=b.respond(self.c,"На "+date)
        self.assertIn("Флорист",r.text)
        self.assertIn("4500",r.question)
        self.assertIn("пионы",r.question)
        self.assertNotIn("89000000001",r.question)

    def test_customer_call(self):
        r=b.respond(self.c,"Время уточните у получателя")
        self.assertIn("позвонить",r.text)
        b.respond(self.c,"с 9 до 11")
        self.assertFalse(db.get_setting("winok:"+self.c))
        o=b._apply_client_state(self.order,self.c,CITY)
        self.assertTrue(o["_время_у_получателя"])
        self.assertIn("09:00",app._format_order(1,self.c,b.Reply(order=o)))

    def test_cancel_draft_choice(self):
        db.set_pending_order(self.c,self.order)
        r=b.respond(self.c,"Отмените заказ")
        self.assertIn("черновик",r.text)
        self.assertTrue(db.get_pending_order(self.c))
        r=b.respond(self.c,"Отменить всё")
        self.assertIn(CITY,r.text)
        self.assertFalse(db.get_pending_order(self.c))
        self.assertEqual(db.get_city(self.c),CITY)
        self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_staff_reason(self):
        with patch.object(app.telegram_bot,"notify_staff_wait") as notify:
            app._to_human(self.c,"Позовите флориста")
            msg=notify.call_args.args[1]
            self.assertIn("Причина",msg)
            self.assertIn("Последнее сообщение",msg)

    def test_where_to_start(self):
        c="tg:where_to_start"
        db.set_city(c,CITY)
        self.assertIn("Подобрать по цене",b.respond(c,"Не знаю, с чего начать").text)
        self.assertIn("повод",b.respond(c,"Подобрать по поводу").text)

    def test_call_does_not_block_address(self):
        b.respond(self.c,"Время уточните у получателя")
        self.assertIn("Адрес доставки",b.respond(self.c,"ул. Лесная 18").text)

    def test_cancel_card_not_draft(self):
        self.order["товары"].append({"название":"Открытка","сумма":100})
        db.set_pending_order(self.c,self.order)
        result=b.respond(self.c,"Отмените открытку")
        self.assertIn("2 000 ₽",result.text)
        self.assertTrue(db.get_pending_order(self.c))
