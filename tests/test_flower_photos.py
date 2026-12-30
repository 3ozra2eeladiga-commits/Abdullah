"""Проверки подбора и отправки без живых клиентов и сетевых вызовов."""
import datetime
import os
import threading
import unittest
from unittest.mock import patch
from contextlib import ExitStack

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain, db, images, catalog, telegram_bot as tg


def bouquet(i, price):
    return dict(code=f"{i:06x}", title=f"Роза и гортензия №{i}", price=price,
                images=[f"photo{i}"], id=f"id-{i}", description="", stock=None)


class Photos(unittest.TestCase):
    def test_phone_and_way(self):
        for digit, way in (("1","доставка"), ("2","самовывоз")):
            self.c += digit
            db.set_city(self.c, self.city)
            db.set_setting("chosen:"+self.c, self.items[0]["code"])
            db.add_message(self.c, "user", "Букет на завтра")
            db.add_message(self.c, "assistant", "Ваш номер телефона?\n\n" + brain.WAY_Q)
            text = self.deliver("80000000001\n"+digit)[-1][1]["text"]
            self.assertNotIn(brain.WAY_Q, text)
            self.assertEqual(brain._contacts(self.c)["me_phone"], "80000000001")
            self.assertEqual(brain._draft(self.c)["получение"], way)

    def test_delivery_needs_recipient_number(self):
        code = self.items[0]["code"]
        db.set_setting("chosen:"+self.c, code)
        db.add_message(self.c,"user","Доставка завтра")
        db.add_message(self.c,"assistant","Имя и телефон получателя? Адрес доставки?")
        for phrase in ("Я не знаю имя но я могу дать свой номер телефона и не знаю какой адрес",
                       "Нет нет я не знаю её номер телефона вы можете адрес сами узнать",
                       "Нет номера", "Не знаю"):
            text = self.deliver(phrase)[-1][1]["text"]
            self.assertIn("номер телефона получателя", text)
            self.assertNotIn("номер фото",text)
            self.assertFalse(db.get_setting("surprise:"+self.c))
            self.assertEqual(db.get_setting("chosen:"+self.c),code)
            self.assertFalse(db.last_order_id(self.c))
        self.deliver("80000000002")
        self.assertEqual(brain._contacts(self.c).get("to_phone"),"80000000002")
        self.assertTrue(db.get_setting("noaddr:"+self.c))

    def test_december_replacements(self):
        import json
        self.items[0]["title"] = "Композиция в коробке / белая роза"
        self.items[1]["title"] = "Композиция / тюльпаны и роза"
        self.items[2]["description"] = "Состав: пионы"
        self.items[4]["title"] = "Композиция в коробке / белая роза и диантус"
        self.items[5]["images"] = self.items[4]["images"]
        db.add_message(self.c, "user", "На 21 декабря")
        text = app._offer_replacements(self.c, {self.items[0]["code"]})
        codes = db.get_setting("album_all:"+self.c).split(",")[10:]
        self.assertEqual(len(codes), 10)
        self.assertEqual(codes[0], self.items[4]["code"])
        self.assertTrue(all(self.items[i]["code"] not in codes for i in (0,1,2,5)))
        self.assertIn("https://naromashke.ru", text)
        self.assertEqual(json.loads(db.get_setting("replacement:"+self.c))["draft_codes"]["20"], codes[-1])

    def test_season_by_order_date(self):
        self.items[0]["title"] = "Букет с тюльпанами"
        for date, available in [("21 декабря", False), ("8 марта", True)]:
            db.add_message(self.c, "user", "Нужны цветы на " + date)
            text = app._offer_replacements(self.c, {self.items[1]["code"]})
            self.assertEqual("тюльпан" in text, available)
        self.assertTrue(catalog.in_season({"title":"Пионовидные розы"}, 12))
        self.assertFalse(catalog.in_season({"title":"Подсолнухи"}, 3))

    def test_catalog_size_hint_actual_album(self):
        db.add_message(self.c, "user", "Нужны на 21 декабря")
        events = self.deliver("Букет до 1500 рублей")
        self.assertIn("Стоимость букетов", events[-1][1]["text"])
        self.assertNotIn("побольше или поменьше", events[-1][1]["text"])
        timer = [args for args, kw in app.threading.Timer.call_args_list if args[0] == 120]
        self.assertEqual(len(timer), 1)
        events.clear()
        timer[0][1]()
        timer[0][1]()
        self.assertEqual([data["text"] for _, data in events], [app.ALBUM_NUDGE])

    def test_city_link_and_season_in_selection(self):
        self.items[0]["title"] = "Тюльпаны"
        db.add_message(self.c, "user", "Нужны на 21 декабря")
        events = self.deliver("Букет до 1500 рублей")
        self.assertNotIn(self.items[0]["code"], db.get_setting("album_all:"+self.c).split(","))
        self.assertEqual(events[-1][1]["text"].count("https://naromashke.ru"), 1)
        self.assertIn("https://mw.naromashke.ru", app._catalog_footer("Фото", "Минеральные Воды"))

    def test_stock_reminder_until_reply(self):
        import json
        old = self.items[0]["code"]
        db.set_setting("chosen:"+self.c, old)
        db.set_setting("phq:"+self.c, json.dumps({"client": self.c, "item": old}))
        with patch.object(tg,"staff_chats",return_value=[123]), patch.object(tg,"send",return_value={"message_id":88}) as send:
            app.on_photo_button(self.c,"no")
            self.assertIn("КЛИЕНТ ЖДЁТ ОТВЕТА", send.call_args.args[1])
            button = send.call_args.kwargs["reply_markup"]["inline_keyboard"][0][0]
            self.assertEqual(button["text"], "💬 Ответить клиенту")
            self.assertFalse(db.is_paused(self.c))
            with patch.object(tg.config,"is_staff",return_value=True), patch.object(tg,"call") as api:
                tg._handle_callback({"id":"cb","data":button["callback_data"],"from":{"id":123},
                                     "message":{"chat":{"id":123},"message_id":88}}, None)
                self.assertTrue(send.call_args.kwargs["reply_markup"]["force_reply"])
                self.assertTrue(db.get_setting("await:"+self.c))
                tg.staff_answered(self.c,"Флорист")
                self.assertFalse(db.get_setting("await:"+self.c))
                self.assertNotIn("КЛИЕНТ ЖДЁТ", str(api.call_args))
                self.assertEqual(api.call_args.kwargs["reply_markup"]["inline_keyboard"], [])

    def test_returning_greeting(self):
        self.assertIn("Я Дана", self.dialogue("Привет!"))
        self.assertEqual(db.get_setting("album_all:"+self.c), self.old)
        self.assertEqual(db.get_city(self.c), self.city)

    def test_greeting_during_order(self):
        code = self.items[0]["code"]
        db.set_setting("chosen:"+self.c,code)
        db.set_setting("lastq:"+self.c,"Сколько штук собрать?")
        self.assertIn("Сколько штук собрать?",self.dialogue("Привет"))
        self.assertEqual(db.get_setting("chosen:"+self.c),code)
        self.assertEqual(db.get_setting("lastq:"+self.c),"Сколько штук собрать?")

    def night_menu(self, hour=5, enter=None):
        now = datetime.datetime(2026, 12, 21, hour, 5, tzinfo=brain._MSK)
        clock = (enter or self.enterContext)(patch.object(brain.datetime, "datetime", wraps=datetime.datetime))
        clock.now.return_value = now
        self.c += "_empty"
        self.assertIn("закрыты", self.deliver("Привет")[-1][1]["text"])
        return self.deliver("1")[-1][1]["text"]

    def test_night_order_asks_only_city(self):
        menu = self.night_menu()
        self.assertIn("21.12", menu)
        self.assertIn("1 — Пятигорск", menu)
        self.assertNotRegex(menu, "какую дату|завтра")

    def test_night_one_then_one_sends_album_without_model(self):
        self.night_menu()
        events = self.deliver("1")
        brain.llm.complete.assert_not_called()
        self.assertEqual(db.get_city(self.c), self.city)
        self.assertEqual(brain._night_target(self.c), "21.12")
        self.assertEqual(events[0][0], "sendMessage")
        self.assertIn(self.city, events[0][1]["text"])
        self.assertIn("sendMediaGroup", [m for m, _ in events])
        self.assertFalse(db.get_setting("chosen:" + self.c))
        self.assertFalse(db.last_order_id(self.c))

    def interrupted_album(self):
        self.night_menu()
        with patch.object(app, "_send_selection", side_effect=SystemExit), self.assertRaises(SystemExit):
            self.deliver("1")
        self.assertIn("Подбираю", self.events[0][1]["text"])
        self.assertFalse(db.get_setting("album_all:" + self.c))

    def test_restart_after_city_recover_on_ping(self):
        self.interrupted_album()
        brain.llm.complete.side_effect = None
        brain.llm.complete.return_value = brain.WAY_Q
        events = self.deliver("Алло")
        self.assertIn("sendMediaGroup", [m for m, _ in events])
        self.assertNotIn("самовывоз", events[-1][1]["text"])
        brain.llm.complete.assert_not_called()
        self.assertFalse(db.get_setting("chosen:" + self.c))
        self.assertFalse(db.get_setting("photo_retry:" + self.c))

    def test_old_interrupted_album_after_wrong_way_prompt(self):
        self.interrupted_album()
        unsent = db.get_setting("photo_retry:" + self.c)
        db.set_setting("shown:" + self.c, unsent)
        db.del_setting("photo_retry:" + self.c)
        db.set_setting("lastq:" + self.c, brain.WAY_Q)
        db.add_message(self.c, "assistant", brain.WAY_Q)
        events = self.deliver("Алло")
        self.assertIn("sendMediaGroup", [m for m, _ in events])
        self.assertEqual(db.get_setting("album_all:" + self.c), unsent)
        self.assertFalse(db.get_setting("lastq:" + self.c))
        self.assertFalse(db.get_setting("chosen:" + self.c))

    def test_resume_album_respects_actual_selection(self):
        self.night_menu()
        self.deliver("1")
        first = db.get_setting("album_all:" + self.c).split(",")[0]
        self.assertIsNone(app._resume_album(self.c, "1"))
        db.set_setting("chosen:" + self.c, first)
        db.set_setting("lastq:" + self.c, brain.WAY_Q)
        self.assertIsNone(app._resume_album(self.c, "Алло"))
        self.assertEqual(db.get_setting("chosen:" + self.c), first)

    def test_restart_city_digit_is_not_a_product(self):
        self.interrupted_album()
        self.assertFalse(db.get_setting("shown:" + self.c))
        self.assertFalse(db.get_setting("seen:" + self.c))
        events = self.deliver("1")
        self.assertIn("sendMediaGroup", [m for m, _ in events])
        self.assertFalse(db.get_setting("chosen:" + self.c))
        self.assertFalse(db.last_order_id(self.c))

    def test_ping_after_album_is_not_checkout(self):
        self.night_menu()
        self.deliver("1")
        brain.llm.complete.side_effect = None
        brain.llm.complete.return_value = brain.WAY_Q
        events = self.deliver("Алло?")
        self.assertEqual([m for m, _ in events], ["sendMessage"])
        self.assertIn("фото", events[0][1]["text"])
        self.assertNotIn("самовывоз", events[0][1]["text"])
        self.assertFalse(db.get_setting("chosen:" + self.c))

    def test_album_timeout_does_not_send_ten_blind_retries(self):
        self.night_menu()
        def fail(method, **kw):
            if method == "sendMediaGroup":
                raise TimeoutError
            return self.api(method, **kw)
        self.call.side_effect = fail
        events = self.deliver("1")
        self.assertNotIn("sendPhoto", [m for m, _ in events])
        self.assertIn("повторить", events[-1][1]["text"])
        self.call.side_effect = self.api
        self.assertIn("sendMediaGroup", [m for m, _ in self.deliver("Алло")])

    def test_where_flowers_after_pickup_then_photo_number(self):
        self.interrupted_album()
        brain.llm.complete.side_effect = None
        brain.llm.complete.return_value = brain.WAY_Q
        self.deliver("Самовывоз сегодня")
        events = self.deliver("Где цветы?")
        self.assertIn("sendMediaGroup", [m for m, _ in events], events[-1][1].get("text"))
        self.assertFalse(db.get_setting("chosen:" + self.c))
        code = db.get_setting("album_all:" + self.c).split(",")[1]
        with patch.object(app, "_avail_request", return_value=True):
            answer = self.deliver("2")[-1][1]["text"]
        self.assertEqual(db.get_setting("chosen:" + self.c), code, answer)
        self.assertNotIn("Доставка или самовывоз", answer)
        self.assertRegex(answer, "магазина|забирать букет")
        self.assertFalse(db.last_order_id(self.c))

    def test_where_flowers_after_interruption(self):
        self.interrupted_album()
        events = self.deliver("Где цветы?")
        self.assertIn("sendMediaGroup", [m for m, _ in events])
        brain.llm.complete.assert_not_called()

    def test_where_flowers_does_not_repeat_checkout_for_delivery(self):
        self.interrupted_album()
        brain.llm.complete.side_effect = None
        brain.llm.complete.return_value = brain.WAY_Q
        self.deliver("Доставка завтра с 12 до 13")
        events = self.deliver("Где букеты?")
        self.assertIn("sendMediaGroup", [m for m, _ in events])
        code = db.get_setting("album_all:" + self.c).split(",")[1]
        with patch.object(app, "_avail_request", return_value=True):
            answer = self.deliver("2")[-1][1]["text"]
        self.assertEqual(db.get_setting("chosen:" + self.c), code, answer)
        self.assertNotIn("Доставка или самовывоз", answer)
        self.assertFalse(db.last_order_id(self.c))

    def test_pickup_before_photos_keeps_shop_and_name(self):
        self.interrupted_album()
        brain.llm.complete.side_effect = None
        brain.llm.complete.return_value = brain.WAY_Q
        db.add_message(self.c, "user", "Самовывоз сегодня")
        db.add_message(self.c, "assistant", brain.PICKUP_TIME_Q)
        db.set_setting("lastq:" + self.c, brain.PICKUP_TIME_Q)
        self.assertIn("Квартал", self.deliver("В 07:30")[-1][1]["text"])
        self.assertIn("08:00", self.deliver("2")[-1][1]["text"])
        shop = db.get_setting("pickup_shop:" + self.c)
        self.assertIn("Украинская", shop)
        db.add_message(self.c, "user", "Тогда в 08:30")
        db.set_setting("contacts:" + self.c, '{"pickup":true,"nophone":true,"me_name":"Анна"}')
        events = self.deliver("Ну ты не отправила букетов")
        self.assertIn("sendMediaGroup", [m for m, _ in events])
        code = db.get_setting("album_all:" + self.c).split(",")[1]
        with patch.object(app, "_avail_request", return_value=True):
            answer = self.deliver("2")[-1][1]["text"]
        self.assertEqual(db.get_setting("chosen:" + self.c), code, answer)
        self.assertEqual(db.get_setting("pickup_shop:" + self.c), shop)
        self.assertNotRegex(answer.lower(), "доставка или самовывоз|ваше имя|телефон|какому времени")
        self.assertEqual(brain._contacts(self.c)["me_name"], "Анна")

    def test_name_after_interrupted_album_restores_photos(self):
        self.interrupted_album()
        db.set_setting("lastq:" + self.c, brain.PICKUP_NO_PHONE_Q)
        db.add_message(self.c, "assistant", brain.PICKUP_NO_PHONE_Q)
        db.add_message(self.c, "user", "Самовывоз сегодня")
        db.set_setting("contacts:" + self.c, '{"pickup":true,"nophone":true}')
        brain.llm.complete.side_effect = None
        brain.llm.complete.return_value = brain.PICKUP_CONTACT_Q
        events = self.deliver("Анна")
        self.assertIn("sendMediaGroup", [m for m, _ in events], events[-1][1].get("text"))
        self.assertFalse(db.get_setting("chosen:" + self.c))

    def test_way_menu_without_selection_returns_to_confirmed_album(self):
        self.night_menu()
        self.deliver("1")
        with patch.object(brain, "_respond_flow", return_value=brain.Reply(text=brain.WAY_Q, city=self.city)):
            answer = self.deliver("Пока смотрю")[-1][1]["text"]
        self.assertIn("номер фото", answer)
        self.assertFalse(db.get_setting("chosen:" + self.c))

    def test_delivery_before_photos_keeps_method(self):
        self.interrupted_album()
        brain.llm.complete.side_effect = None
        brain.llm.complete.return_value = brain.WAY_Q
        db.add_message(self.c, "user", "Доставка завтра с 12 до 13")
        events = self.deliver("Вы не прислали фото")
        self.assertIn("sendMediaGroup", [m for m, _ in events])
        code = db.get_setting("album_all:" + self.c).split(",")[1]
        with patch.object(app, "_avail_request", return_value=True):
            answer = self.deliver("2")[-1][1]["text"]
        self.assertEqual(db.get_setting("chosen:" + self.c), code)
        self.assertNotIn("Доставка или самовывоз", answer)
        self.assertFalse(db.get_setting("pickup_shop:" + self.c))
        self.assertFalse(db.last_order_id(self.c))

    def test_city_after_silence(self):
        for delay in (120, 180, 600):
            with self.subTest(delay=delay), ExitStack() as stack:
                self.c = f"tgb:night_wait_{delay}"
                now = datetime.datetime(2026, 12, 21, 5, 5, tzinfo=brain._MSK)
                with patch.object(app.time, "time", return_value=now.timestamp()) as wall:
                    self.night_menu(enter=stack.enter_context)
                    wall.return_value += delay
                    brain.datetime.datetime.now.return_value = now + datetime.timedelta(seconds=delay)
                    self.events.clear()
                    with patch.object(app, "_typing_slots") as slots:
                        slots.acquire.return_value = False
                        app.deliver_debounced(self.c, "1")
                        self.assertEqual(app.threading.Timer.call_args.args[0], 2)
                        app._flush_pending(self.c)
                self.assertEqual(db.get_city(self.c), self.city)
                self.assertIn("sendMediaGroup", [m for m, _ in self.events])
                self.assertFalse(db.get_setting("chosen:" + self.c))

    def test_typing_does_not_hold_polling_thread(self):
        started, release, finished = threading.Event(), threading.Event(), threading.Event()
        def slow_typing(client):
            started.set()
            release.wait(3)
            finished.set()
        with patch.object(tg, "typing", side_effect=slow_typing), patch.object(app, "deliver") as deliver:
            try:
                app.deliver_debounced(self.c, "один")
                self.assertTrue(started.wait(1))
                self.assertFalse(finished.is_set())
                with patch.object(app, "_typing_slots", threading.BoundedSemaphore(0)):
                    app.deliver_debounced(self.c, "букет")
                app._flush_pending(self.c)
                deliver.assert_called_once_with(self.c, "один\nбукет", quote="")
            finally:
                release.set()
                finished.wait(1)
                app._pending.pop(self.c, None)

    def test_nudge_rechecks_after_waiting_for_chat(self):
        class BusyChat:
            def __enter__(lock):
                app._last_incoming[self.c] = 121
            def __exit__(lock, *args):
                pass
        with patch.dict(app._client_locks, {self.c: BusyChat()}), patch.dict(app._last_incoming, {self.c: 0}):
            app._album_nudge(self.c, 1)
        self.assertFalse(self.events)
        self.assertFalse(db.get_setting("albumnudge:" + self.c))

    def test_night_next_day_second_city(self):
        self.night_menu(23)
        with patch.dict(brain.catalog.by_city, {"Минеральные Воды": self.cc}):
            events = self.deliver("2")
        brain.llm.complete.assert_not_called()
        self.assertEqual(db.get_city(self.c), "Минеральные Воды")
        self.assertEqual(brain._night_target(self.c), "22.12")
        self.assertIn("sendMediaGroup", [m for m, _ in events])

    def test_night_empty_catalog_does_not_promise_photos(self):
        self.night_menu()
        with patch.dict(brain.catalog.by_city, {self.city: catalog.Catalog("mock")}):
            events = self.deliver("1")
        brain.llm.complete.assert_not_called()
        self.assertEqual([m for m, _ in events], ["sendMessage"])
        self.assertIn("каталог", events[0][1]["text"].lower())
        self.assertNotIn("Вот варианты", events[0][1]["text"])

    def test_intro_closed(self):
        self.c += "_night"
        note = "Сейчас магазины закрыты 🌙\n1 — оформить заказ на завтра\n2 — напишу позже"
        with patch.object(brain,"_closed_now_note",return_value=note):
            reply=brain.respond(self.c,"Привет")
        self.assertIn(note,reply.text)
        self.assertIn("Я Дана",reply.text)
        self.assertFalse(brain.CITY_QUESTION.search(reply.text))

    def test_baseline_from_greeting_to_method_after_choice(self):
        self.c += "_baseline_fresh"
        first = self.dialogue("Здравствуйте!")
        self.assertIn("Я Дана", first)
        self.assertIn("В какой город", first)
        self.assertNotIn("дату", first)
        second = self.dialogue("Пятигорск")
        self.assertIn("дату", second)
        self.assertFalse(any(m == "sendMediaGroup" for m, _ in self.events))
        self.dialogue("На завтра")
        self.assertTrue(any(m == "sendMediaGroup" for m, _ in self.events))
        self.assertFalse(db.get_setting("chosen:" + self.c))
        shown = db.get_setting("album_all:" + self.c).split(",")
        with patch.object(app, "_avail_request", return_value=True):
            text = self.dialogue("1")
        self.assertEqual(db.get_setting("chosen:" + self.c), shown[0])
        self.assertIn(brain.WAY_Q, text)
        self.assertFalse(db.last_order_id(self.c))

    def test_short_intro_with_city(self):
        self.c += "_known"
        db.set_city(self.c,self.city)
        reply = self.dialogue("Привет")
        self.assertIn("Я Дана, онлайн-помощник магазина",reply)
        self.assertIn(brain.DATE_ONLY_Q,reply)
        self.assertFalse(brain.CITY_QUESTION.search(reply))

    def test_short_intro_without_city(self):
        for greeting in ("Привет", "Здравствуйте!", "Добрый вечер"):
            self.c += "_new"
            reply = self.dialogue(greeting)
            self.assertIn("Я Дана, онлайн-помощник магазина",reply)
            self.assertIn("В какой город нужны цветы?",reply)
            self.assertNotIn("дату",reply)
            self.assertIn("1 — Пятигорск",reply)
            self.assertEqual(reply.count("Я Дана"),1)
            self.dialogue("1")
            self.assertEqual(db.get_city(self.c),self.city)

    def test_unconfirmed_handoff_can_retry_during_pause(self):
        db.pause(self.c,1)
        with patch.object(tg,"notify_staff_wait",return_value=[("1",1)]) as staff:
            self.dialogue("Вы точно передали мой вопрос?")
            self.dialogue("Да")
            staff.assert_called_once()

    def test_waiting_with_receipt(self):
        db.set_setting("await:"+self.c,"123")
        db.set_setting("awaitmsgs:"+self.c,'[{"c":"1","m":42}]')
        db.pause(self.c,1)
        self.assertIn("Вопрос отправлен", self.dialogue("Вы точно передали мой вопрос?"))

    def test_no_pack_for_missing_choice(self):
        answer=self.dialogue("Нет, флориста не надо. Давайте сами")
        self.assertNotIn("15",answer)
        self.assertNotIn(brain.PACK_Q,answer)

    def test_price_only_missing_city(self):
        self.c+="_new"
        r=brain.respond(self.c,"Сколько стоит доставка? Только цену, пожалуйста")
        self.assertIn("город",r.text)
        self.assertFalse(r.delivery_dest)

    def test_check_before_payment(self):
        answer=self.dialogue("А вдруг я оплачу, а цветов нет?")
        self.assertIn("Сначала флорист проверит",answer)
        self.assertFalse(db.get_pending_order(self.c))

    def test_chat_only(self):
        db.set_setting("call_before:"+self.c,"1")
        self.assertIn("только сюда",self.dialogue("Не звоните, я на работе"))
        self.assertFalse(db.get_setting("call_before:"+self.c))
        self.assertTrue(db.get_setting("chat_only:"+self.c))
        brain.start_new_order(self.c)
        self.assertFalse(db.get_setting("chat_only:"+self.c))

    def test_delivery_price_short(self):
        db.set_setting("delivery_town:"+self.c,"Юца")
        r=brain.respond(self.c,"Сколько стоит доставка? Только цену, пожалуйста")
        self.assertEqual(r.delivery_dest,"Юца")
        self.assertEqual(r.text,"Уточню у флориста 🌸")

    def test_short_ok_after_offer(self):
        with patch.object(tg,"notify_staff_wait",return_value=[("1",1)]) as staff:
            self.dialogue("Вы человек или робот?")
            self.dialogue("ок")
            staff.assert_called_once()

    def test_waiting_check_and_reminder(self):
        db.set_setting("await:"+self.c,"123")
        db.pause(self.c,1)
        with patch.object(tg,"notify_staff",return_value=[("1",1)]) as notify:
            self.assertIn("нет подтверждения", self.dialogue("Вы точно передали мой вопрос?").lower())
            notify.assert_not_called()
            self.assertIn("Напомнила", self.dialogue("Есть кто-нибудь? Я всё ещё жду"))
            self.dialogue("Есть кто-нибудь? Я всё ещё жду")
            notify.assert_called_once()
            self.assertTrue(db.is_paused(self.c))

    def test_give_up_after_misunderstanding(self):
        with patch.object(tg,"notify_staff_wait",return_value=[("1",1)]) as notify:
            self.dialogue("Да нет же, вы опять не поняли")
            self.assertIn("флорист", self.dialogue("Ладно, ничего не надо"))
            notify.assert_called_once()

    def test_selected_shop_hours(self):
        address,hours=brain._city_shops(self.city)[1]
        db.set_setting("pickup_shop:"+self.c,brain._shop_full(address))
        self.assertEqual(self.dialogue("Где забрать и до скольки работаете?"),brain._shop_full(address)+" · "+hours)

    def test_continue_with_actual_quantity(self):
        self.cc.sections=[(catalog.SOURCES[5][0],self.items)]
        db.set_setting("chosen:"+self.c,self.items[0]["code"])
        db.set_setting("roseqty:"+self.c,"21")
        db.add_message(self.c,"assistant","Хотите позвать флориста?")
        answer=self.dialogue("Нет, флориста не надо. Давайте сами")
        self.assertIn("21",answer)
        self.assertIn(brain._pack_options(21*self.items[0]["price"]),answer)
        self.assertFalse(db.is_paused(self.c))

    def test_correct_roses_then_city(self):
        self.c += "_new"
        self.cc.sections=[(catalog.SOURCES[5][0],self.items)]
        self.assertIn("город",self.dialogue("Я же просила розы, зачем вы мне букеты шлёте?"))
        self.assertIn(brain.DATE_ONLY_Q,self.dialogue("Пятигорск"))
        self.dialogue("На завтра")
        self.assertEqual(db.get_setting("roses:"+self.c),"роза")
        self.assertTrue(any(m=="sendMediaGroup" for m,k in self.events))

    def dialogue(self, text):
        with patch.object(brain, "_closed_now_note", return_value=""), \
             patch.object(brain.llm, "complete", return_value=""):
            return "\n".join(k.get("text","") for m,k in self.deliver(text) if m=="sendMessage")

    def test_dana_intro(self):
        self.c += "_fresh"
        intro = self.dialogue("Здравствуйте! Хочу заказать цветы")
        self.assertIn("Я Дана",intro)
        self.assertIn("В какой город нужны цветы?",intro)
        self.assertNotIn("дату",intro)
        self.assertTrue(brain.CITY_QUESTION.search(intro))

    def test_dana_urgent_roses(self):
        self.c += "_fresh"
        self.cc.sections=[(catalog.SOURCES[5][0],self.items)]
        answer=self.dialogue("Пятигорск, розы до 3 000, побыстрее")
        self.assertIn("Я Дана",answer)
        self.assertIn("виртуальный помощник",answer)
        self.assertIn("Если понадобится ещё",answer)
        self.assertTrue(db.get_setting("asap:"+self.c))
        self.assertTrue(any(m=="sendMediaGroup" for m,k in self.events))
        self.assertEqual(db.get_setting("rose_limit:"+self.c),"3000")

    def test_dana_identity_and_consent(self):
        with patch.object(tg,"notify_staff_wait",return_value=[("1",1)]) as staff:
            self.assertIn("на основе ИИ",self.dialogue("Вы человек или робот?"))
            staff.assert_not_called()
            self.dialogue("Да")
            staff.assert_called_once()
            self.assertTrue(db.is_paused(self.c))

    def test_dana_direct_handoff(self):
        for i,msg in enumerate(("Можно с кем-то из магазина поговорить?", "Только не бот, пожалуйста")):
            self.c+=str(i)
            db.add_message(self.c,"user","Ищу тюльпаны")
            with patch.object(tg,"notify_staff_wait",return_value=[("1",1)]) as staff:
                self.assertIn("повторять",self.dialogue(msg).lower())
                self.assertIn("тюльпаны",staff.call_args.args[1])
                self.assertTrue(db.is_paused(self.c))

    def test_dana_failed_handoff(self):
        with patch.object(tg,"notify_staff_wait",return_value=[]):
            self.assertIn("не удалось",self.dialogue("Только не бот, пожалуйста").lower())
            self.assertFalse(db.is_paused(self.c))

    def test_direct_operator_handoff_requires_receipt_and_can_retry(self):
        for phrase in ("Позовите оператора", "Хочу поговорить с человеком"):
            for confirmed in (False, True):
                with self.subTest(phrase=phrase, confirmed=confirmed):
                    self.c += "_retry"
                    with patch.object(tg, "notify_staff_wait", return_value=[]) as staff:
                        answer = self.dialogue(phrase)
                        self.assertIn("не удалось", answer.lower())
                        self.assertFalse(db.is_paused(self.c))
                        self.assertEqual(staff.call_count, 1)
                        self.assertNotIn("передала флористу", answer.lower())
                        staff.return_value = [("1", 1)] if confirmed else []
                        answer = self.dialogue("Да")
                        self.assertEqual(staff.call_count, 2)
                        self.assertEqual(db.is_paused(self.c), confirmed)
                        self.assertEqual("не удалось" in answer.lower(), not confirmed)

    def test_dana_repeat_city(self):
        answer=self.dialogue("Я же уже сказал, Пятигорск!")
        self.assertIn("Извините за повтор",answer)
        self.assertTrue(any(m=="sendMediaGroup" for m,k in self.events))

    def test_dana_fix_wrong_category(self):
        self.cc.sections=[(catalog.SOURCES[5][0],self.items[:8]),(catalog.SOURCES[1][0],self.items[8:])]
        answer=self.dialogue("Я же просила розы, зачем вы мне букеты шлёте?")
        self.assertIn("Извините за путаницу",answer)
        self.assertTrue(db.get_setting("shown:"+self.c))
        self.assertTrue(set(db.get_setting("shown:"+self.c).split(",")) <= {x["code"] for x in self.items[:8]})

    def test_dana_ask_before_handoff(self):
        with patch.object(tg,"notify_staff_wait") as staff:
            self.assertIn("Подойдёт?",self.dialogue("Да нет же, вы опять не поняли"))
            self.dialogue("Нет")
            staff.assert_not_called()
            self.assertFalse(db.is_paused(self.c))

    def test_dana_retry_with_link(self):
        db.set_setting("photo_batch:"+self.c,self.old)
        answer=self.dialogue("Ну и где фотографии?")
        self.assertIn("naromashke.ru/pop",answer)
        self.assertTrue(any(m=="sendMediaGroup" for m,k in self.events))

    def test_dana_question_after_failure(self):
        db.set_setting("photo_retry:"+self.c,self.old)
        app._photo_problem(self.c)
        self.dialogue("?")
        self.assertTrue(any(m=="sendMediaGroup" for m,k in self.events))
        self.assertFalse(db.get_setting("photo_retry:"+self.c))

    def test_no_substitutions_requested(self):
        oid=db.save_order(self.c,{"комментарий":"розы без замен"})
        db.set_setting(f"ostatus:{oid}","check")
        with patch.object(tg,"notify_staff_wait"), patch.object(tg,"send_client_album") as album:
            app.on_check(oid,"no")
            album.assert_not_called()

    def test_rose_replacement_and_failed_handoff(self):
        import json
        self.cc.sections=[(catalog.SOURCES[5][0],self.items[:4]),(catalog.SOURCES[1][0],self.items[4:])]
        db.set_setting("phq:rose",json.dumps({"client":self.c,"item":self.items[0]["code"]}))
        with patch.object(tg,"notify_staff_wait",return_value=[]) as staff:
            app.on_photo_button("rose","no")
            self.assertEqual(db.get_setting("album_all:"+self.c).split(",")[10:],
                             [it["code"] for it in self.items[1:4]])
            app.deliver(self.c,"11")
            self.assertIn("не удалось передать",self.events[-1][1]["text"])
            db.set_setting("active_order:"+self.c,"123")
            staff.reset_mock()
            app.deliver(self.c,"11")
            staff.assert_not_called()
            self.assertFalse(db.get_setting("replacement:"+self.c))

    def _draft_replacement(self):
        import json
        old = self.items[0]["code"]
        db.set_setting("chosen:" + self.c, old)
        db.set_setting("phq:" + self.c, json.dumps({"client": self.c, "item": old}))
        self.enterContext(patch.object(tg, "notify_staff_wait", return_value=[("test", 11)]))
        staff = self.enterContext(patch.object(tg, "notify_staff_photo", return_value=[("test", 12)]))
        app.on_photo_button(self.c, "no")
        return staff

    def test_draft_replacement_collects_details(self):
        staff = self._draft_replacement()
        out = self.deliver("11")[-1][1]["text"]
        self.assertIn("Доставка или самовывоз", out)
        self.assertFalse(db.is_paused(self.c))
        staff.assert_called_once()
        self.assertIn("ph:ok:", str(staff.call_args.kwargs["buttons"]))
        self.assertIn("ph:no:", str(staff.call_args.kwargs["buttons"]))
        self.assertEqual(db.get_setting("chosen:" + self.c), db.get_setting("album_all:" + self.c).split(",")[10])
        brain.llm.complete.side_effect = None
        brain.llm.complete.return_value = brain.WAY_Q
        self.assertIn("Орджоникидзе", self.deliver("2")[-1][1]["text"])
        self.assertFalse(db.last_order_id(self.c))

    def test_draft_replacement_asks_card_once(self):
        db.add_message(self.c, "user", "Самовывоз завтра в 15:00")
        db.set_setting("pickup_shop:" + self.c, brain._shop_full(brain._city_shops(self.city)[0][0]))
        db.set_setting("contacts:" + self.c, '{"pickup":true,"me_name":"Анна","nophone":true}')
        self._draft_replacement()
        out = self.deliver("11")[-1][1]["text"]
        self.assertIn("Открытку", out)
        self.assertNotRegex(out, "телефон|Доставка или самовывоз")
        qid = db.get_setting("phq_seq")
        app.on_photo_button(qid, "ok")
        self.assertIn("есть в наличии", self.events[-1][1]["text"])
        self.assertNotIn("Открытку", self.events[-1][1]["text"])
        self.assertFalse(db.last_order_id(self.c))

    def test_draft_replacement_failed_send_keeps_choice_open(self):
        staff = self._draft_replacement()
        staff.return_value = []
        out = self.deliver("11")[-1][1]["text"]
        self.assertIn("не удалось", out)
        self.assertFalse(db.get_setting("chosen:" + self.c))
        self.assertTrue(db.get_setting("replacement:" + self.c))

    def test_rejected_replacement_keeps_draft_without_unavailable_flowers(self):
        self._draft_replacement()
        self.deliver("11")
        rejected = db.get_setting("chosen:" + self.c)
        app.on_photo_button(db.get_setting("phq_seq"), "no")
        new = db.get_setting("album_all:" + self.c).split(",")[13:]
        self.assertTrue(new)
        self.assertNotIn(rejected, new)
        self.assertNotIn(self.items[0]["code"], new)
        self.assertFalse(db.get_setting("chosen:" + self.c))
        self.assertFalse(db.last_order_id(self.c))

    def test_stale_replacement_answer_ignored(self):
        self._draft_replacement()
        self.deliver("11")
        db.set_setting("chosen:" + self.c, self.items[8]["code"])
        self.events.clear()
        app.on_photo_button(db.get_setting("phq_seq"), "ok")
        self.assertFalse(self.events)

    def test_replacement_summary_needs_stock_check(self):
        self._draft_replacement()
        self.deliver("11")
        order = {"город": self.city, "получение": "самовывоз", "товары": []}
        db.set_pending_order(self.c, order)
        shown = brain._order_summary(order)
        self.assertFalse(app._confirm_summary(self.c, "да", shown).order)
        self.assertFalse(db.last_order_id(self.c))
        app.on_photo_button(db.get_setting("phq_seq"), "ok")
        self.assertEqual(app._confirm_summary(self.c, "да", shown).order, order)

    def test_replacements_require_florist_check(self):
        original=self.items[0]
        self.items[1]["stock"]=0
        order={"товары":[{"код":original["code"]}]}
        oid=db.save_order(self.c,order)
        db.set_setting(f"ostatus:{oid}","check")
        with patch.object(tg,"notify_staff_wait",return_value=[("1",1)]) as staff:
            app.on_check(oid,"no")
            self.assertTrue(staff.call_args.kwargs["stock_reminder"])
            codes=db.get_setting("album_all:"+self.c).split(",")[10:]
            self.assertTrue(codes)
            self.assertNotIn(original["code"],codes)
            self.assertNotIn(self.items[1]["code"],codes)
            app.deliver(self.c,"11")
            self.assertIn(self.cc.by_code[codes[0]]["title"],staff.call_args.args[1])
            self.assertIn(str(db.order_no(oid)),staff.call_args.args[1])
            self.assertEqual(db.get_order(oid)[1],order)
            self.assertTrue(db.is_paused(self.c))

    def test_unavailable_photo_delivery_fails(self):
        import json
        db.set_setting("phq:test",json.dumps({"client":self.c,"item":self.items[0]["code"]}))
        with patch.object(tg,"notify_staff_wait"), patch.object(tg,"send_client_album",return_value=[]) as album:
            app.on_photo_button("test","no")
            album.assert_called_once()
            self.assertTrue(db.is_paused(self.c))
            self.assertFalse(db.get_setting("replacement:"+self.c))

    def test_partial_album_retries_only_missing_with_continuous_numbers(self):
        a,b,c=self.items[:3]
        with patch.object(tg,"send_client_album",side_effect=[[a["code"],b["code"]],[c["code"]]]) as album:
            sent=app._send_selection(self.c,[a,b,c],{"seen":self.old,"shown":self.old})
        self.assertEqual(sent,[a["code"],b["code"],c["code"]])
        self.assertEqual(album.call_args.args[1],[c])
        self.assertEqual(album.call_args.kwargs["start"],12)
        self.assertEqual(db.get_setting("album_all:"+self.c),self.old+","+",".join(sent))

    def test_missing_product_link(self):
        item=self.items[0]
        item["id"]="12345678-1234-1234-1234-123456789abc"
        db.set_setting("photo_retry:"+self.c,item["code"])
        self.assertIn("https://naromashke.ru/item?bukid=item-"+item["id"],app._photo_problem(self.c,True))

    def test_unlinked_album_reactions(self):
        for t in ("Эту","❤️","😍"):
            with self.subTest(t=t):
                client=self.c+t
                db.set_city(client,self.city)
                db.set_setting("album_all:"+client,self.old)
                reply=brain.respond(client,t)
                self.assertIn("номер фото",reply.text.lower())
                self.assertFalse(db.get_setting("chosen:"+client))
                self.assertFalse(reply.order)

    def test_unknown_shop_item_requests_screenshot(self):
        r=brain.respond(self.c,"https://naromashke.ru/item?bukid=item-12345678-1234-1234-1234-123456789abc")
        self.assertIn("скриншот",r.text)
        self.assertFalse(r.photos)
        self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_voice_address_without_time(self):
        review=tg._voice_delivery_review("Доставка на улицу Весенняя, дом 15, телефон 89000000000")
        self.assertIn("Весенняя",review)
        self.assertIn("15",review)
        self.assertNotIn("89000000000",review)
        self.assertNotIn("время",review)

    def test_typo_asks_before_setting_city(self):
        client=self.c+"_new"
        db.add_message(client,"assistant",brain.SHORT_CITY)
        r=brain.respond(client,"Пятигорк")
        self.assertIn("Пятигорск?",r.text)
        self.assertFalse(db.get_city(client))
        brain.respond(client,"Да")
        self.assertEqual(db.get_city(client),self.city)


    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.city = "Пятигорск"
        self.c = "tgb:" + self._testMethodName
        self.cc = catalog.Catalog("mock")
        self.items = [bouquet(i,1000+i*50) for i in range(1,41)]
        self.cc.sections = [(catalog.SOURCES[1][0],self.items)]
        self.cc.by_code = {x["code"]:x for x in self.items}
        stack.enter_context(patch.dict(brain.catalog.by_city, {self.city:self.cc}))
        stack.enter_context(patch.object(tg, "_biz_conn_id", return_value="biz"))
        stack.enter_context(patch.object(images,"Image",None))
        stack.enter_context(patch.object(app.threading,"Timer"))
        stack.enter_context(patch.object(brain.llm,"complete",side_effect=AssertionError("unexpected AI")))
        self.events = []
        self.call = stack.enter_context(patch.object(tg,"call",side_effect=self.api))
        db.set_city(self.c, self.city)
        db.add_message(self.c,"user","Пятигорск, букет завтра до 5000 рублей")
        db.add_message(self.c,"assistant","Какой букет нравится?")
        self.old = ",".join(x["code"] for x in self.items[-10:])
        for key in ("album_all", "shown", "seen"):
            db.set_setting(f"{key}:{self.c}",self.old)

    def api(self,method,**kw):
        self.events.append((method,kw))
        self.assertEqual(kw.get("business_connection_id"),"biz")
        if method=="sendMediaGroup":
            return [{"message_id":i+1} for i in range(len(kw["media"]))]
        return {"message_id":100+len(self.events)}

    def deliver(self,text):
        self.events.clear()
        app.deliver(self.c,text)
        return self.events

    def _urgent_album(self, previous=False, greeting="Привет"):
        self.c += "_fresh"
        if previous:
            db.set_setting(f"roseqty:{self.c}", "25")
            db.set_setting(f"fl:{self.c}", "роза")
        with patch.object(brain, "_closed_now_note", return_value=""), \
                patch.object(brain.llm, "complete", return_value="") as ai:
            self.deliver(greeting)
            self.deliver("Энергетик")
            self.assertEqual(db.get_setting(f"lastq:{self.c}"), brain.DATE_ONLY_Q)
            ai.reset_mock()
            events = self.deliver("В ближайшее время")
            self.assertEqual([k for k, _ in events].count("sendMediaGroup"), 1)
            self.assertNotIn("25 роз", " ".join(v.get("text", "") for _, v in events))
            self.assertFalse(db.get_setting(f"roseqty:{self.c}"))
            self.assertTrue(db.get_setting(f"asap:{self.c}"))
            ai.assert_not_called()

    def test_urgent_date_keeps_current_budget(self):
        self._urgent_album(greeting="Привет, нужен букет до 2000 рублей")
        media = next(v["media"] for k, v in self.events if k == "sendMediaGroup")
        allowed = {it["images"][0] for it in self.items if it["price"] <= 2000}
        self.assertTrue(media)
        self.assertTrue(all(x["media"] in allowed for x in media))

    def test_urgent_date_album_without_ai(self):
        self._urgent_album()

    def test_urgent_album_keeps_timing_warning(self):
        warning = "Сегодня мало времени для срочного заказа"
        with patch.object(brain, "_too_late_today_msg", side_effect=lambda t,*args: warning if "как можно скорее" in t else ""):
            self._urgent_album()
        self.assertTrue(any(warning in v.get("text","") for k,v in self.events))

    def test_urgent_date_ignores_old_roses(self):
        self._urgent_album(previous=True)

    def test_screenshot(self):
        events = self.deliver("На 2000р что-то есть?")
        self.assertEqual([e[0] for e in events],["sendMediaGroup","sendMessage"])
        photos = events[0][1]["media"]
        self.assertEqual(len(photos),10)
        self.assertTrue(photos[0]["caption"].startswith("11. "))
        self.assertIn("2 000",events[1][1]["text"])
        first = [x["media"] for x in photos]
        self.assertTrue(all(int(x[5:])<=20 for x in first))
        retry = self.deliver("Фото не пришло")
        self.assertEqual([x["media"] for x in retry[0][1]["media"]],first)
        more = self.deliver("А ещё?")
        self.assertFalse(set(first) & {x["media"] for x in more[0][1]["media"]})
        self.assertTrue(all(int(x["media"][5:])<=20 for x in more[0][1]["media"]))
        self.assertEqual(self.deliver("Ещё")[0][0],"sendMessage")

    def test_budgets(self):
        for phrase in ("Есть что-нибудь на 2 000 ₽?", "На две тысячи что-нибудь есть?", "Покажите до 2 тыс", "Букеты до 2000?", "На 2000р что-то есть?"):
            with self.subTest(phrase=phrase):
                reply = brain.respond(self.c, phrase)
                self.assertTrue(reply.photos)
                self.assertTrue(all(x["price"]<=2000 for x in reply.photos))
        reply = brain.respond(self.c,"Что есть от 2100 до 2500?")
        self.assertTrue(reply.photos)
        self.assertTrue(all(2100<=x["price"]<=2500 for x in reply.photos))

    def test_empty(self):
        events = self.deliver("Есть букеты до 800 ₽?")
        self.assertEqual([x[0] for x in events],["sendMessage"])
        self.assertNotIn("нравится",events[0][1]["text"])
        self.assertEqual(db.get_setting("album_all:"+self.c), self.old)

    def test_media_failure(self):
        def fail(method,**kw):
            if method == "sendMediaGroup":
                raise TimeoutError
            if method == "sendPhoto":
                return None
            return self.api(method,**kw)
        self.call.side_effect=fail
        events=self.deliver("На 2000р что-то есть?")
        self.assertIn("Не удалось", events[0][1]["text"])
        for key in ("seen","shown","album_all"):
            self.assertEqual(db.get_setting(key+":"+self.c),self.old)
        self.call.side_effect=self.api
        self.assertEqual(self.deliver("Повторить")[0][0],"sendMediaGroup")

    def test_partial(self):
        def fail(method,**kw):
            if method=="sendMediaGroup" or kw.get("photo")=="photo20":
                return None
            return self.api(method,**kw)
        self.call.side_effect=fail
        events=self.deliver("На 2000р что-то есть?")
        self.assertIn("Часть фото",events[-1][1]["text"])
        self.assertTrue(events[0][1]["caption"].startswith("11. "))
        self.assertEqual(len(db.get_setting("album_all:"+self.c).split(",")),19)
        self.assertEqual(brain._picked_by_digit(self.c,"11",self.city)[0]["code"],self.items[18]["code"])
        self.call.side_effect=self.api
        self.assertEqual(self.deliver("Не вижу фото")[0][1]["photo"], "photo20")

    def test_no_phantom(self):
        with patch.object(brain,"respond",return_value=brain.Reply(text="Вот что подойдёт:\n\nКакой нравится?")):
            events=self.deliver("Есть ещё?")
        self.assertNotIn("Какой нравится",events[0][1]["text"])

    def test_context(self):
        for s in ("Беру за 2000", "Сколько стоит доставка на 2000?", "Букет №891", "С 20 до 22", "Как 3, но на 2000", "За 2300"):
            self.assertIsNone(brain._photo_selection(self.c,self.city,s),s)
        db.set_setting("chosen:"+self.c,self.items[1]["code"])
        self.assertIsNone(brain._photo_selection(self.c,self.city,"На 2000р что-то есть?"))

    def test_slow_download(self):
        def read(url):
            if url=="photo20":
                raise TimeoutError
            return b"jpeg"
        import json
        def upload(method,**kw):
            if method == "sendMediaGroup":
                self.assertEqual(len(kw["files"]),9)
                kw["media"]=json.loads(kw["media"])
            return self.api(method, **kw)
        self.call.side_effect=upload
        with patch.object(images,"Image",True),patch.object(images,"jpeg_bytes",side_effect=read),patch.object(images,"numbered_jpeg_bytes",return_value=b"numbered"):
            events=self.deliver("На 2000р что-то есть?")
        self.assertEqual([x[0] for x in events],["sendMediaGroup","sendPhoto","sendMessage"])
        self.assertEqual(events[1][1]["photo"],"photo20")
        self.assertTrue(events[1][1]["caption"].startswith("20. "))
        self.assertEqual(brain._picked_by_digit(self.c,"20",self.city)[0]["code"], self.items[19]["code"])

    def test_single_failure(self):
        def fail(method,**kw):
            return None if method=="sendPhoto" else self.api(method,**kw)
        self.call.side_effect=fail
        self.assertIn("Не удалось",self.deliver("Что есть до 1050 р?")[0][1]["text"])
        self.assertEqual(db.get_setting("shown:"+self.c), self.old)
        self.call.side_effect=self.api
        self.assertEqual(self.deliver("Повторить")[0][1]["photo"],"photo1")

    def test_staff_limit(self):
        self.deliver("На 2000р что-то есть?")
        self.events.clear()
        app.on_more(self.c)
        self.assertEqual(self.events[0][0], "sendMediaGroup")
        self.assertTrue(all(int(x["media"][5:])<=20 for x in self.events[0][1]["media"]))

    def test_zoom_by_number(self):
        for msg in ("Фото 3 покрупнее","Покрупнее №3"):
            events=self.deliver(msg)
            self.assertEqual([m for m,k in events],["sendPhoto"])
            self.assertEqual(events[0][1]["photo"],self.items[-8]["images"][0])
            self.assertTrue(events[0][1]["caption"].startswith("3. "))
            self.assertEqual(db.get_setting("album_all:"+self.c),self.old)
            self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_zoom_reply(self):
        db.set_setting("chosen:"+self.c,self.items[-1]["code"])
        app.deliver(self.c,"Покрупнее",quote=self.items[-10]["title"])
        self.assertTrue(self.events[0][1]["caption"].startswith("1. "))
        self.assertEqual(db.get_setting("chosen:"+self.c),self.items[-1]["code"])
        self.assertTrue(self.deliver("Покрупнее")[0][1]["caption"].startswith("10. "))
        self.assertIn("Какое фото",self.deliver("Фото 99 покрупнее")[0][1]["text"])

    def test_comparison(self):
        events=self.deliver("Чем отличаются фото 1 и 3?")
        self.assertEqual([x[0] for x in events],["sendPhoto","sendPhoto","sendMessage"])
        self.assertIn("№1 дешевле на 100 ₽",events[-1][1]["text"])
        self.assertEqual(db.get_setting("album_all:"+self.c),self.old)
        self.assertFalse(db.get_setting("chosen:"+self.c))
        with patch.object(brain.llm,"complete",return_value="Отличный выбор 🌸"):
            r=brain.respond(self.c,"3")
            self.assertIn(self.items[-8]["title"],r.text)
            self.assertIn("2 650 ₽",r.text)
            self.assertEqual(db.get_setting("chosen:"+self.c),self.items[-8]["code"])

class MariaReplies(unittest.TestCase):
    setUp = Photos.setUp
    api = Photos.api
    deliver = Photos.deliver

    def test_unknown_site_number(self):
        r = brain.respond(self.c, "Есть букет 891 с вашего сайта?")
        self.assertIn("ссылку", r.text)
        self.assertEqual(self.city, db.get_city(self.c))
        self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_custom_offer(self):
        text = self.deliver("Что есть до 1000 р?")[-1][1]["text"]
        self.assertIn("индивидуальн", text)
        self.assertIn("Позовите флориста", text)
        self.assertIn("1 000 ₽", text)

    def test_one_caption(self):
        method, info = self.deliver("Что есть до 1050 р?")[0]
        self.assertEqual(method, "sendPhoto")
        self.assertIn(self.items[0]["title"], info["caption"])
        self.assertIn("1050 ₽", info["caption"])

    def test_repeat_error(self):
        self.call.side_effect=lambda method,**kw: None if method=="sendPhoto" else self.api(method,**kw)
        self.deliver("Что есть до 1050 р?")
        self.assertIn("https://naromashke.ru/pop", self.deliver("Повторить")[-1][1]["text"])

    def test_staff_status(self):
        oid=db.save_order(self.c, {"получение":"доставка","время":"с 20:00 до 22:00"})
        db.set_setting("active_order:"+self.c,str(oid))
        db.pause(self.c, 1)
        with patch.object(tg,"notify_staff_wait") as notify:
            for msg,expected in [("Где курьер?", "с 20:00 до 22:00"),("Как оплатить?", "способе оплаты"),
                                 ("Я оплатил", "сообщает об оплате"),("Не оплатил","Вопрос по заказу")]:
                notify.reset_mock()
                self.deliver(msg)
                card=notify.call_args.args[1]
                self.assertIn(expected,card)
                self.assertIn("№"+str(db.order_no(oid)),card)
                self.assertIn(msg,card)
                self.assertFalse(self.events)

    def test_repeat_yes_during_review(self):
        oid = db.save_order(self.c, {"дата":"завтра"})
        db.set_setting("active_order:"+self.c, str(oid))
        db.set_setting("ocheck:"+self.c, str(oid))
        db.set_setting(f"ostatus:{oid}", "check")
        with patch.object(db, "save_order") as save, patch.object(tg, "notify_staff_order") as notify:
            for answer in ("Да", "да!"):
                events = self.deliver(answer)
                self.assertEqual(len(events), 1)
                self.assertIn(f"№{db.order_no(oid)} (на {db.order_day(oid)})", events[0][1]["text"])
            self.assertFalse(self.deliver("ок"))
            save.assert_not_called()
            notify.assert_not_called()

    def test_repeat_yes_no_foreign_or_unrelated_number(self):
        oid = db.save_order("other", {})
        db.set_setting("active_order:"+self.c, str(oid))
        db.set_setting("ocheck:"+self.c, str(oid))
        db.set_setting(f"ostatus:{oid}", "check")
        self.assertFalse(self.deliver("да"))
        db.set_setting("active_order:"+self.c, str(db.save_order(self.c, {})))
        self.assertFalse(self.deliver("да"))

    def test_change_pending(self):
        oid=db.save_order(self.c,{})
        db.set_setting("active_order:"+self.c,str(oid))
        with patch.object(tg,"notify_staff_wait",return_value=[("mock",1)]):
            self.deliver("Измените адрес доставки")
            self.assertIn("пока не подтверждено",self.deliver("1")[-1][1]["text"])

    def test_two_orders(self):
        for i,msg in enumerate(("Мне нужно оформить два заказа", "Хочу сделать 2 заказа")):
            c=self.c+str(i)
            if i:
                db.set_city(c,self.city)
            r=brain.respond(c,msg)
            self.assertIn("по очереди",r.text)
            self.assertEqual("город" in r.text,not i)
            self.assertFalse(r.order)

    def test_cancel_request_only(self):
        oid=db.save_order(self.c,{})
        db.set_setting("active_order:"+self.c,str(oid))
        with patch.object(tg,"notify_staff_wait",return_value=[("mock",1)]) as staff:
            self.deliver("Хочу отменить оплаченный заказ")
            self.assertIn("Дождитесь подтверждения", self.deliver("1")[-1][1]["text"])
            self.assertIn("возврат", staff.call_args.args[1])
            self.assertFalse(db.get_setting("ostatus:"+str(oid)))

    def test_unrelated_order(self):
        oid=db.save_order("tg:other",{"получение":"доставка","время":"с 10:00 до 14:00"})
        db.set_setting("active_order:"+self.c,str(oid))
        card=app._staff_order_question(self.c,"Где курьер?")
        self.assertNotIn("10:00",card)
        self.assertNotIn("№",card)

    def test_failed_notice(self):
        oid=db.save_order(self.c,{})
        db.set_setting("active_order:"+self.c,str(oid))
        with patch.object(tg,"notify_staff_wait",return_value=[]):
            self.deliver("Измените адрес доставки")
            self.assertIn("Не удалось",self.deliver("1")[-1][1]["text"])

    def test_budget_reaches_staff(self):
        offer=self.deliver("Что есть до 1000 р?")[-1][1]["text"]
        with patch.object(tg,"notify_staff_wait",return_value=[("mock",1)]) as staff:
            self.deliver(offer.split("«")[-1].split("»")[0])
            self.assertIn("1 000 ₽", staff.call_args.args[1])

    def test_mw_roses_link(self):
        city="Минеральные Воды"
        db.set_city(self.c,city)
        self.cc.sections=[(catalog.SOURCES[5][0],self.items)]
        db.set_setting("photo_retry:"+self.c,self.items[0]["code"])
        with patch.dict(brain.catalog.by_city,{city:self.cc}):
            self.assertIn("https://mw.naromashke.ru/roses",app._photo_problem(self.c,True))

    def test_cancellation_question(self):
        self.assertNotIn("возврат",app._staff_order_question(self.c,"Можно отменить заказ?"))
