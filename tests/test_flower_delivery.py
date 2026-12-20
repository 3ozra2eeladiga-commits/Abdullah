"""Локальная проверка диалогов без запросов к Telegram, сайту и ИИ."""
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain as b, db

PYT = "Пятигорск"
MW = "Минеральные Воды"


class Delivery(unittest.TestCase):
    def setUp(self):
        self.client = "tg:" + self._testMethodName
        db.set_city(self.client, PYT)
        db.add_message(self.client, "user", "Доставка завтра")
        db.add_message(self.client, "assistant", "Подскажите, пожалуйста, точное время")
        guard = patch.object(b.llm, "complete", side_effect=AssertionError("unexpected AI"))
        guard.start()
        self.addCleanup(guard.stop)

    def test_correction_and_ticket(self):
        c = self.client
        self.assertIn("до 22:00", b.respond(c, "С 22 до 24").text)
        answer = b.respond(c, "С 20 до 22").text
        span = "с 20:00 до 22:00"
        self.assertIn(span, answer)
        self.assertNotIn("21:30", answer)
        self.assertNotIn("Время и адрес", answer)
        order = {"получение":"доставка", "город":PYT, "время":"22:00", "адрес":"ул. Примерная 1",
                 "товары":[{"название":"Розы","цена":1500,"кол-во":1}]}
        b._apply_client_state(order, c, PYT)
        self.assertEqual(order["время"], span)
        self.assertIn(span, b._order_summary(order))
        oid = db.save_order(c, order)
        self.assertEqual(app._format_order(oid, c, b.Reply(order=order)).count(span), 1)
        self.assertNotIn("не успеем", b._order_missing(order, "доставка завтра с 20 до 22") or "")

    def test_words(self):
        self.assertIn("с 10:00 до 14:00", b.respond(self.client, "с десяти утра до двух часов дня").text)

    def test_minutes(self):
        self.assertIn("с 10:15 до 14:45", b.respond(self.client, "10:15–14:45").text)
        self.assertIn("с 20:00 до 22:00", b.respond(self.client, "20–22").text)

    def test_boundaries(self):
        self.assertFalse(b._closed_hours_msg(22, PYT, "к 22:00"))
        self.assertTrue(b._closed_hours_msg(22, PYT, "к 22:01"))
        self.assertTrue(b._closed_hours_msg(20, MW, "с 20 до 22"))
        self.assertFalse(b._closed_hours_msg(20, MW, "с 18 до 20"))
        for t in ("с 7 до 10", "с 20 до 22:01", "с 20 до 19", "с 22 до 24"):
            self.assertTrue(b._span_error(b._time_span(t), PYT))
        self.assertEqual(b._delivery_window("19.12","22:00",PYT),"с 21:00 до 22:00")
        self.assertEqual(b._delivery_window("19.12","20:00",MW),"с 19:00 до 20:00")
        self.assertEqual(b._delivery_window("19.12","14:00",PYT),"с 13:30 до 14:30")
        self.assertEqual(b._delivery_window("31.12","с 10 до 14",PYT),"с 10:00 до 14:00")

    def test_change(self):
        c = self.client
        b.respond(c, "к 22:00")
        b.respond(c, "2")
        self.assertIn("с 10:00 до 14:00", b.respond(c, "с 10 до 14").text)
        self.assertFalse(db.get_setting("exacttime:"+c))
        self.assertEqual(b._latest_time([m["content"] for m in db.history(c,60) if m["role"]=="user"]), "с 10:00 до 14:00")

    def test_close_confirmation(self):
        c = self.client
        offer = b.respond(c, "к 22:00").text
        self.assertIn("с 21:00 до 22:00", offer)
        self.assertNotIn("точно", offer)
        self.assertIn("с 21:00 до 22:00", b.respond(c, "1").text)
        self.assertFalse(db.get_setting("exacttime:"+c))
        o = {"получение":"доставка", "город":PYT, "время":"21:30", "_точно":"21:30"}
        b._apply_client_state(o, c, PYT)
        self.assertEqual(o["время"], "с 21:00 до 22:00")
        self.assertNotIn("21:30", b._order_summary(o))
        self.assertNotIn("21:30", app._format_order(db.save_order(c,o), c, b.Reply(order=o)))

    def test_old_button(self):
        c = self.client
        db.set_setting("hoursfix:"+c, "|21:30")
        db.set_setting("lastq:"+c, "Мы доставляем с 08:00 до 22:00 🌸 К 22:00 не успеем.")
        self.assertIn("с 21:00 до 22:00", b.respond(c, "1").text)

    def test_short(self):
        c = self.client
        self.assertIn("с 21:00 до 22:00", b.respond(c, "с 21:30 до 22:00").text)
        self.assertIn("один час", b.respond(c, "нужно точно").text)
        self.assertIn("с 21:00 до 22:00", b.respond(c, "да").text)
        self.assertEqual(b._delivery_window("31.12","21:30", PYT),"с 21:00 до 22:00")

    def test_mw(self):
        c = self.client
        db.set_city(c,MW)
        self.assertIn("с 19:00 до 20:00", b.respond(c, "с 20 до 22").text)
        self.assertIn("с 19:00 до 20:00", b.respond(c, "1").text)

    def test_other_numbers(self):
        for s in ("Доставка в течение 1–2 часов", "доставка ул. Ленина 10-14", "с 10 до 20 роз", "с 20 до 22 тысяч", "15-25 роз", "ул. Ленина 10-14", "доставка 20.12", "8 900 123-20-22"):
            self.assertIsNone(b._time_span(s), s)

    def test_reference(self):
        c = self.client
        item = dict(code="aa1234",title="Букет №891 / гортензия",price=7510,images=["image"],id="aa1234-xyz")
        db.set_setting("album_all:"+c, ",".join(str(i) for i in range(10)))
        with patch.dict(b.catalog.get_city(PYT).by_code, {item["code"]:item}):
            for t, quote in [("А есть букет 891",""),("Это с сайта","А есть букет 891"),("А есть букет 891 с вашего сайта","")]:
                reply = b.respond(c,t,quote=quote)
                self.assertIn("7 510",reply.text)
                self.assertEqual(reply.photos,[item])
            for t in ("букет 891 ₽","букет 891 роза","букет на 891", "букет 3"):
                self.assertFalse(b._picked_by_number(t,PYT,c))

    def test_two_matching_bouquets_in_summary(self):
        item = {"код":"abc123","название":"Букет роз","кол-во":1,"цена_за_шт":1500,"сумма":1500}
        order = {"товары":[item,item.copy()],"сумма_товаров":3000}
        text = b._order_summary(order)
        self.assertIn("✦ Букет роз × 2 — 3 000 ₽", text)
        self.assertEqual(text.count("✦"),1)
        self.assertEqual(len(order["товары"]),2)
        order["товары"][1]["код"]="abc124"
        self.assertEqual(b._order_summary(order).count("✦"),2)

    def test_free_wrap_visible(self):
        self.assertIn("— 0 ₽, с цветами 1 500 ₽", b._pack_options(1500).splitlines()[1])
        order = {"товары":[], "упаковка":"бесплатная ("+b._pack_free()+")", "_упаковка_выбрана":True}
        self.assertIn("— 0 ₽", b._order_summary(order))
        order["упаковка"]="пышная"
        self.assertNotIn("— 0 ₽", b._order_summary(order))

    def test_ambiguous_dot_names_month(self):
        reply = b.respond(self.client,"15.10")
        self.assertIn("15 октября", reply.text)
        self.assertIn("15:10", reply.text)
        self.assertFalse(db.get_setting("winok:"+self.client))

    def test_cart(self):
        o = {"товары":[{"название":"Антуриум, роза, нобилис и др."},{"название":"Открытка «Поздравляю»"}],
             "получение":"доставка", "дата":"сегодня", "время":"с 20:00 до 22:00", "адрес":"ул. Примерная, 1",
             "заказчик":"Анна", "получатель":"Мария", "открытка":"С праздником!", "сумма_товаров":1649}
        parts = b._order_summary(o).split("\n\n")
        self.assertEqual(parts[1], "✦ Антуриум, роза, нобилис и др.\n✦ Открытка «Поздравляю»")
        self.assertTrue(parts[2].startswith("Доставка сегодня с 20:00 до 22:00\nул. Примерная, 1\n"))
        self.assertEqual(parts[3], "Заказчик — Анна\nПолучатель — Мария")
        self.assertEqual(parts[4], "Текст на открытке\n«С праздником!»")
        self.assertEqual(parts[5:], ["Итого: 1 649 ₽ + доставка", "Всё верно?"])

    def test_pickup_cart(self):
        text = b._order_summary({"получение":"самовывоз", "дата":"завтра","время":"12:00",
            "товары":[{"название":"Роза","кол-во":15}], "сумма_товаров":3000,"открытка":"нет"})
        self.assertIn("✦ Роза × 15\n\nСамовывоз завтра к 12:00",text)
        self.assertNotIn("доставка",text)
        self.assertNotIn("открытке",text)

    def test_preview_before_choosing(self):
        item=dict(code="aa1234",title="Букет №891 / гортензия, роза и эустома",price=7510,images=["image"],id="id",stock=None)
        with patch.dict(b.catalog.get_city(PYT).by_code,{item["code"]:item}):
            for i,answer in enumerate(["Нет","Да"]):
                c="tg:preview891"+str(i)
                first=b.respond(c,"Есть ли в наличии букет 891?")
                self.assertIn("город",first.text)
                preview=b.respond(c,"1")
                self.assertIn("Вы имеете в виду этот букет?",preview.text)
                self.assertIn(item["title"],preview.text)
                self.assertEqual(preview.photos,[item])
                self.assertFalse(db.get_setting("chosen:"+c))
                self.assertFalse(preview.avail_item)
                r=b.respond(c,answer)
                if i:
                    self.assertEqual(db.get_setting("chosen:"+c),item["code"])
                    self.assertEqual(r.avail_item,item)
                else:
                    self.assertFalse(db.get_setting("chosen:"+c))

    def test_evening_shared(self):
        for t in ("с 8 до 10 вечера","с восьми до десяти вечера","с 8 до десяти вечера"):
            self.assertEqual(b._time_span(b._spoken_money_time(t)),(1200,1320))
        self.assertEqual(b._time_span("с 8 утра до 10 вечера"),(480,1320))
        self.assertEqual(b._time_span("с 8 до 10"),(480,600))
        self.assertIn("20:00–22:00",b.respond(self.client,"с 8 до 10 вечера").text)

    def test_partial_window(self):
        c=self.client
        answer=b.respond(c,"с 18 до 23").text
        self.assertIn("с 18:00 до 22:00",answer)
        self.assertIn("Подойдёт?",answer)
        self.assertFalse(db.get_setting("winok:"+c))
        b.respond(c,"да")
        self.assertEqual(db.get_setting("winok:"+c),"с 18:00 до 22:00")
        self.assertIn("с 08:00 до 11:00",b.respond(c,"с 7 до 11").text)
        b.respond(c,"нет")
        self.assertFalse(db.get_setting("winok:"+c))

    def test_address_requote(self):
        c = self.client
        db.set_setting("chosen:"+c, "abc")
        self.assertNotIn("пересчит", b.respond(c,"ул. Лесная 10").text)
        self.assertIn("пересчит", b.respond(c,"ул. Лесная 12").text)
        self.assertNotIn("пересчит", b.respond(c,"ул. Лесная 12").text)
        oid = db.save_order(c,{"получение":"доставка","адрес":"ул. Лесная 12"})
        self.assertIn("пересчит", b._apply_order_edit(c,PYT,oid,"адрес","ул. Лесная 14").text)
        self.assertNotIn("пересчит", b._apply_order_edit(c,PYT,oid,"адрес","ул. Лесная 14").text)
