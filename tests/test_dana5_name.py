"""Дана №5-26. Для оформления достаточно имени. Старые анкеты по-прежнему читаются."""
import json
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import brain as b, db


class NameQuestions(unittest.TestCase):
    def setUp(self):
        self.c = "tg:name_" + self._testMethodName
        self.city = "Пятигорск"
        db.set_city(self.c, self.city)
        db.set_setting("chosen:" + self.c, "demo")
        self.enterContext(patch.object(b.llm, "complete", return_value="Хорошо"))
        self.enterContext(patch.object(b, "_closed_now_note", return_value=""))

    def test_name_form_offers_surname_but_accepts_first_name(self):
        for method in ("Доставка", "Самовывоз"):
            with self.subTest(method=method):
                text = b._next_question([method + " завтра"], self.city)
                self.assertIn("1. Ваша фамилия и имя (можно только имя)\n2. Ваш телефон", text)
                self.assertNotRegex(text.lower(), "фио|отчеств")

    def test_legacy_form_keeps_name_and_phone(self):
        db.add_message(self.c, "user", "Доставка завтра")
        old = "Для заказа нужно:\n1. Ваши ФИО\n2. Ваш телефон\n\nОтветьте по пунктам, с цифрами 🌸"
        db.add_message(self.c, "assistant", old)
        db.set_setting("lastq:" + self.c, old)
        b.respond(self.c, "1. Анна Петрова 2. 89000000001")
        st = b._contacts(self.c)
        self.assertEqual(st.get("me_name"), "Анна Петрова")
        self.assertEqual(st.get("me_phone"), "89000000001")

    def test_saved_name_only_missing_phone(self):
        db.set_setting("contacts:" + self.c, json.dumps({"me_name": "Анна"}))
        for method in ("Самовывоз завтра в 11:00", "Доставка завтра"):
            with self.subTest(method=method):
                question = b._next_question([method], self.city, b._known_order(self.c))
                self.assertRegex(question.lower(), "ваш (?:номер )?телефон")
                self.assertNotRegex(question.lower(), "ваше имя|как вас зовут|фамил|фио")

    def test_model_reasks_sender_when_only_phone_missing(self):
        db.set_setting("contacts:" + self.c, json.dumps({"me_name": "Анна"}))
        for prompt in ("Как вас зовут?", "Назовите ваши ФИО?", "Подскажите вашу фамилию.",
                       "Напишите ваше имя и телефон."):
            with self.subTest(prompt=prompt):
                out, done = b._polish_ai_text(prompt, self.c, self.city, ["Самовывоз завтра в 11:00"])
                self.assertFalse(done)
                self.assertRegex(out.lower(), "ваш (?:номер )?телефон")
                self.assertNotRegex(out.lower(), "ваше имя|как вас зовут|фамил|фио")

    def test_still_ask_for_recipient(self):
        db.set_setting("contacts:" + self.c, json.dumps({"me_name": "Анна", "me_phone": "89000000001"}))
        out, done = b._polish_ai_text("Как зовут получателя?", self.c, self.city, ["Доставка завтра"])
        self.assertFalse(done)
        self.assertIn("Как зовут получателя?", out)

    def test_already_answered_does_not_repeat_name(self):
        db.set_setting("contacts:" + self.c, json.dumps({"me_name": "Анна"}))
        db.add_message(self.c, "user", "Самовывоз завтра в 11:00")
        db.add_message(self.c, "assistant", "Напишите ваш телефон")
        db.set_setting("lastq:" + self.c, "Напишите ваш телефон")
        with patch.object(b.llm, "complete", return_value="Назовите ваши ФИО?"):
            reply = b.respond(self.c, "Я уже ответил")
        self.assertRegex(reply.text.lower(), "ваш (?:номер )?телефон")
        self.assertNotRegex(reply.text.lower(), "ваше имя|как вас зовут|фамил|фио")
        self.assertEqual(b._contacts(self.c)["me_name"], "Анна")
        self.assertFalse(reply.order)

    def test_known_name_missing_phone_blocks_confirmation(self):
        order = {"товары": [{"название": "Букет"}], "получение": "доставка", "город": self.city,
                 "дата": "завтра", "время": "с 10:00 до 11:00", "адрес": "ул. Ленина, 10",
                 "заказчик": "Анна", "получатель": "Мария, 89000000002", "открытка": "нет"}
        missing = b._order_missing(order, "Доставка завтра с 10 до 11\nАнна\nМария 89000000002\nБез открытки")
        self.assertIn("Ваш телефон", missing)
        self.assertNotIn("имя", missing.lower())


class CombinedForm(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(b, "shops_closed_now", return_value=False))
        self.c = "tg:combo_" + self._testMethodName
        db.set_city(self.c, "Пятигорск")
        db.set_setting("chosen:" + self.c, "demo")
        self.enterContext(patch.object(b.llm, "complete", return_value="Как вас зовут?"))
        self.enterContext(patch.object(b, "_closed_now_note", return_value=""))
        db.add_message(self.c, "user", "Букет" if self._testMethodName == "test_date_after_way" else "Букет на завтра")
        db.add_message(self.c, "assistant", b.WAY_Q)
        db.set_setting("lastq:" + self.c, b.WAY_Q)

    def test_delivery(self):
        q = """Для заказа нужно:
1. Ваша фамилия и имя (можно только имя)
2. Ваш телефон
3. Имя и телефон получателя
4. Адрес доставки (улица, дом, квартира, подъезд, этаж)
5. Интервал доставки от часа (например, с 18:00 до 19:00)

Ответьте по пунктам, с цифрами 🌸"""
        self.assertIn(q, b.respond(self.c, "1").text)
        self.assertEqual(db.get_setting("lastq:" + self.c), q)
        b.respond(self.c, "1. Анна\n2. 80000000001\n3. Олег 80000000002\n4. ул. Мира, 10\n5. с 14 до 16")
        self.assertEqual(b._contacts(self.c).get("me_name"), "Анна")
        self.assertEqual(b._contacts(self.c).get("to_phone"), "80000000002")

    def test_pickup(self):
        self.assertIn("Украинская", b.respond(self.c, "2").text)
        self.assertIn(b._form_q([1, 2, 6]), b.respond(self.c, "1").text)

    def test_surname(self):
        q = b._form_q([1, 2, 3, 8, 7])
        db.add_message(self.c, "user", "Доставка")
        db.add_message(self.c, "assistant", q)
        db.set_setting("lastq:" + self.c, q)
        self.assertIn("Достаточно имени", b.respond(self.c, "Фамилию не дам").text)
        self.assertFalse(db.get_setting("ownref:" + self.c))

    def test_partial(self):
        b.respond(self.c, "Доставка")
        out = b.respond(self.c, "Анна").text
        self.assertEqual(b._contacts(self.c).get("me_name"), "Анна")
        self.assertIn("телефон", out.lower())
        self.assertNotIn("Ваше имя", out)

    def test_date_after_way(self):
        self.assertIn(b.DATE_Q, b.respond(self.c, "1").text)
        self.assertIn(b._form_q([1, 2, 3, 8, 7]), b.respond(self.c, "Завтра").text)
