import os
import unittest
from unittest.mock import patch
os.environ["DB_PATH"] = ":memory:"
from bot import brain as b, db


class Dana5(unittest.TestCase):
    def setUp(self):
        self.c = "tgb:" + self._testMethodName
        db.set_city(self.c, "Пятигорск")
        db.set_setting("chosen:"+self.c, "demo")
        db.add_message(self.c, "user", "Доставка завтра")
        stub = patch.object(b.llm, "complete", return_value="Открытку добавим?")
        self.addCleanup(stub.stop)
        stub.start()

    def ask(self, question):
        db.add_message(self.c, "assistant", question)
        db.set_setting("lastq:"+self.c, question)

    def test_reply(self):
        data = "Анна 89000000001"
        db.add_message(self.c, "user", data)
        self.ask("Ваше имя и телефон?")
        result = b.respond(self.c, "Вот", quote=data)
        self.assertIn("вижу", result.text)
        self.assertEqual(b._contacts(self.c)["me_phone"], "89000000001")
        self.assertNotIn("to_phone", b._contacts(self.c))

    def test_short(self):
        data = "Анна 8900000001"
        db.add_message(self.c, "user", data)
        self.ask("Ваше имя и телефон?")
        result = b.respond(self.c, "Вот", quote=data)
        self.assertIn("11 цифр", result.text)
        self.assertEqual(b._contacts(self.c)["me_name"], "Анна")
        self.assertFalse(b._contacts(self.c).get("me_phone"))

    def test_address(self):
        self.ask(b.ADDRESS_Q)
        reply = b.respond(self.c, "Адрес сами узнаете?")
        self.assertIn("у получателя", reply.text)
        order = {"получение":"доставка"}
        b._apply_client_state(order, self.c, "Пятигорск")
        self.assertIn("узнать у получателя", order["комментарий"])

    def test_change(self):
        self.ask(b.CARD_ASK_Q.format(min=50))
        result = b.respond(self.c, "Я адрес хочу поменять")
        self.assertIn("новый адрес", result.text)
        self.assertNotIn("открыт", result.text.lower())
        result = b.respond(self.c, "ул. Ленина, 15")
        self.assertEqual(b._known_order(self.c)["адрес"], "ул. Ленина, 15")

    def test_move(self):
        b._save_draft(self.c, {"адрес":"ул. Старая, 10", "получение":"доставка"})
        self.ask(b.CARD_ASK_Q.format(min=50))
        reply = b.respond(self.c, "Она уехала, позвоните ей сами")
        self.assertIn("у получателя", reply.text)
        order = {"получение":"доставка","адрес":"ул. Старая, 10"}
        b._apply_client_state(order, self.c, "Пятигорск")
        self.assertEqual(order["адрес"], "узнать у получателя")

    def test_quoted_address(self):
        data = "ул. Ленина, 15"
        db.add_message(self.c, "user", data)
        self.ask(b.ADDRESS_Q)
        b.respond(self.c, "Сюда", quote=data)
        self.assertEqual(b._draft(self.c).get("адрес"), data)

    def test_own_number(self):
        data = "89000000001"
        db.add_message(self.c, "user", data)
        self.ask("Ваш телефон?")
        result = b.respond(self.c, "Да, это мой номер", quote=data)
        self.assertIn("Номер сохранила", result.text)
        self.assertEqual(b._contacts(self.c)["me_phone"], data)

    def test_unrelated_quote(self):
        self.ask("Ваш телефон?")
        b.respond(self.c, "Вот", quote="Анна 89000000001")
        self.assertFalse(b._contacts(self.c).get("me_phone"))

    def test_secret(self):
        self.ask("Имя и телефон получателя?")
        result = b.respond(self.c, "Пусть будет секрет")
        self.assertIn("не раскроем", result.text)
        order = {"получение":"доставка"}
        b._apply_client_state(order, self.c, "Пятигорск")
        self.assertIn("Не раскрывать отправителя", order["комментарий"])

    def test_missing_name(self):
        self.ask("Ваше имя и телефон?")
        result = b.respond(self.c, "Не хочу называть своё имя")
        self.assertIn("имя", result.text)
        self.assertIn("получателю", result.text)

    def test_no_phone(self):
        self.ask("Имя и телефон получателя?")
        result = b.respond(self.c, "Не знаю телефон получателя")
        self.assertIn("связаться", result.text)

