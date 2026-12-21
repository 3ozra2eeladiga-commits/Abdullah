"""Public album numbers and numbered checkout answers, synthetic data only."""
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import brain as b, db, catalog


class AlbumForm(unittest.TestCase):
    def setUp(self):
        self.c = "tgb:albumform_" + self._testMethodName
        db.add_message(self.c, "user", "Букет на завтра")
        city = "Пятигорск"
        db.set_city(self.c, city)
        self.ai = self.enterContext(patch.object(b.llm, "complete", return_value="Другой товар — 2399 ₽"))
        self.shop = catalog.Catalog("synthetic")
        self.shop.by_code = {"abc672": dict(code="abc672", title="Букет №672 / кустовая роза, хризантема",
                                            images=["mock"], price=2699, description="")}
        self.enterContext(patch.dict(b.catalog.by_city, {city: self.shop}))
        db.set_setting("album_all:"+self.c, ",".join(["unknown"]*28 + ["abc672", "missing"]))

    def test_price(self):
        for msg in ("29 сколько стоит", "Сколько стоит 29?", "Фото №29 почём?", "А 29-й сколько?",
                    "цена 29", "стоимость букета под номером 29", "29 по чём", "29 скок стоит",
                    "Подскажите, пожалуйста, сколько будет стоить вариант 29?", "29 цена?",
                    "Сколько стоит букет №672 с сайта?", "29 за сколько", "какая цена у 29-го?"):
            with self.subTest(msg=msg):
                out = b.respond(self.c, msg).text
                self.assertIn("Букет №672 / кустовая роза, хризантема — 2 699 ₽", out)
                self.assertFalse(db.get_setting("chosen:"+self.c))
        self.ai.assert_not_called()

    def test_missing(self):
        for msg in ("30 сколько стоит", "цена фото 31", "99 почём", "Сколько стоит букет №999?"):
            self.assertNotIn("₽", b.respond(self.c, msg).text)
        self.ai.assert_not_called()

    def form(self, number):
        db.set_setting("chosen:"+self.c, "abc672")
        db.add_message(self.c, "user", "Доставка завтра с 14 до 16")
        q = b._form_q([1, 2, 3, 8])
        db.add_message(self.c, "assistant", "Флорист подтвердила наличие 🌸\n\n"+q)
        db.set_setting("lastq:"+self.c, q)
        self.ai.return_value = "А ваш номер телефона?"
        return b.respond(self.c, f"1. Анна Петрова\n2. {number}\n3. Елена 89000000002\n4. Орджоникидзе 2").text

    def test_complete(self):
        out = self.form("89000000001")
        self.assertNotIn("телефон", out.lower(), out)
        self.assertEqual(b._contacts(self.c)["me_phone"], "89000000001")
        self.assertEqual(b._contacts(self.c)["to_phone"], "89000000002")

    def test_short(self):
        out = self.form("8900000001")
        self.assertEqual(b._contacts(self.c)["to_name"], "Елена")
        self.assertIn("10 цифр", out)
        self.assertEqual(b._contacts(self.c)["to_phone"], "89000000002")
        b.respond(self.c, "89000000001")
        self.assertEqual(b._contacts(self.c)["me_phone"], "89000000001")
        self.assertEqual(b._contacts(self.c)["to_phone"], "89000000002")

        self.check_roles()

    def test_lines(self):
        for fmt in ("{}", "{i} {}", "{i}) {}", "{i}. {}"):
            with self.subTest(fmt=fmt):
                self.c += "x"
                db.set_city(self.c, "Пятигорск")
                db.set_setting("chosen:"+self.c, "abc672")
                db.add_message(self.c, "user", "Доставка завтра с 14 до 16")
                q = b._form_q([1, 2, 3, 8])
                db.add_message(self.c, "assistant", q)
                db.set_setting("lastq:"+self.c, q)
                lines = ["Анна Петрова", "89000000001", "Елена 89000000002", "Орджоникидзе 2"]
                b.respond(self.c, "\n\n".join(fmt.format(v, i=i) for i, v in enumerate(lines, 1)))
                self.check_roles()

    def check_roles(self):
        order = {"получение": "доставка", "заказчик": "Елена", "получатель": "Анна Петрова"}
        b._apply_client_state(order, self.c, "Пятигорск")
        self.assertEqual(order["заказчик"], "Анна Петрова, 89000000001")
        self.assertEqual(order["получатель"], "Елена, 89000000002")
        summary = b._order_summary(order)
        self.assertIn("Заказчик — Анна Петрова, 89000000001", summary)
        self.assertIn("Получатель — Елена, 89000000002", summary)

    def test_caption(self):
        caption = "29. Букет №672 / кустовая роза, хризантема — 2399 ₽"
        self.assertIn("2 699 ₽", b.respond(self.c, "Сколько стоит?", quote=caption).text)
        self.assertNotIn("₽", b.respond(self.c, "Цена?", quote="29. Другой букет").text)
        self.ai.assert_not_called()

    def test_other_questions(self):
        for msg in ("29", "Сколько стоит 29 роз?", "Цена доставки к 15:00?", "Сколько цветов в букете 29?"):
            self.assertIsNone(b._album_price(self.c, msg, ""))

    def test_shorter_form(self):
        fields = b._shown_fields(b._form_q([2, 3, 8]))
        answer = b._form_fields("1 89000000001\n2 Елена 89000000002\n3 Ул. Мира 2", fields)
        self.assertEqual(answer, {2: "89000000001", 3: "Елена 89000000002", 8: "Ул. Мира 2"})

    def test_delivery_interval_survives_phone_correction(self):
        self.ai.return_value = "Открытку добавим?"
        for i, window in enumerate(("18-19", "18 – 19", "18—19", "18:00-19:00", "с 18 до 19", "18-20")):
            with self.subTest(window=window):
                c = self.c + str(i)
                db.add_message(c, "user", "Доставка завтра, ул. Мира, 10")
                db.set_city(c, "Пятигорск")
                db.set_setting("chosen:"+c, "abc672")
                q = b._form_q([1, 2, 3, 7])
                db.add_message(c, "assistant", q)
                db.set_setting("lastq:"+c, q)
                reply = b.respond(c, f"1. Анна Петрова\n2. 8900000001\n3. Елена 89000000002\n4. {window}")
                self.assertIn("10 цифр", reply.text)
                out = b.respond(c, "89000000001").text
                self.assertNotIn(b.TIME_Q, out)
                order = {"получение": "доставка", "адрес": "ул. Мира, 10"}
                b._apply_client_state(order, c, "Пятигорск")
                expected = "с 18:00 до 20:00" if window == "18-20" else "с 18:00 до 19:00"
                self.assertEqual(order.get("время"), expected)
                self.assertIn(expected, b._order_summary(order))
