"""Дана · форма №1: закрепляем единый выбор города, включая заказ по фото."""
import unittest
from unittest.mock import patch
import test_flower_photos as base

app, b, db, tg = base.app, base.brain, base.db, base.tg
MENU = ("В какой город нужны цветы?\n"
        "1 — Пятигорск\n"
        "2 — Минеральные Воды\n"
        "3 — другое (напишите ваш город или посёлок)")


class CityContract(unittest.TestCase):
    def setUp(self):
        self.client = "tg:city_contract_" + self._testMethodName
        for obj, attr, result in [(b, "_closed_now_note", ""), (b, "shops_closed_now", False),
                                  (b.llm, "complete", None)]:
            p = patch.object(obj, attr, return_value=result)
            mock = p.start()
            if attr == "complete":
                mock.side_effect = AssertionError("Unexpected AI call")
            self.addCleanup(p.stop)

    def check_menu(self, text):
        self.assertIn(MENU, text)
        self.assertNotIn("Ответьте цифрой", text)
        self.assertNotIn("Из какого города заказ", text)

    def test_text_scenarios(self):
        for i, message in enumerate(("Здравствуйте!", "Хочу заказать цветы", "Нужны розы",
                                     "Нужен букет на завтра", "Белые розы и гортензии")):
            with self.subTest(message=message):
                text = b.respond(self.client + str(i), message).text
                self.check_menu(text)
        self.check_menu(b._next_question([], None))
        self.assertIn(MENU, b._city_rules())

    def test_text_answers(self):
        for i, (answer, city, town) in enumerate((
            ("1", "Пятигорск", ""), ("2", "Минеральные Воды", ""),
            ("Пятигорск", "Пятигорск", ""), ("Минеральные Воды", "Минеральные Воды", ""),
            ("Юца", "Пятигорск", "Юца"), ("3", "Пятигорск", "Юца"),
            ("другое", "Пятигорск", "Юца"))):
            with self.subTest(answer=answer):
                c = self.client + str(i)
                self.check_menu(b.respond(c, "Здравствуйте!").text)
                r = b.respond(c, answer)
                if answer in ("3", "другое"):
                    self.assertEqual(r.text, b.OTHER_CITY_Q)
                    self.assertIsNone(db.get_city(c))
                    r = b.respond(c, "Юца")
                self.assertEqual(db.get_city(c), city)
                self.assertEqual(db.get_setting("delivery_town:" + c) or "", town)
                self.assertNotIn(MENU, r.text)

    def test_short_model_fallback_is_normalized(self):
        for i, question in enumerate(("В какой город?", "В каком городе нужны цветы?", "Из какого города заказ?")):
            with self.subTest(question=question):
                c = self.client + str(i)
                with patch.object(b, "_respond_flow", return_value=b.Reply(text=question)):
                    self.assertEqual(b.respond(c, "Нужны цветы").text, MENU)

    def test_photo_city_answers(self):
        for i, (answer, city, town) in enumerate((
            ("1", "Пятигорск", ""), ("2", "Минеральные Воды", ""),
            ("Пятигорск", "Пятигорск", ""), ("Минеральные Воды", "Минеральные Воды", ""),
            ("Юца", "Пятигорск", "Юца"), ("3", "Пятигорск", "Юца"),
            ("другое", "Пятигорск", "Юца"), ("второй", "Минеральные Воды", ""))):
            with self.subTest(answer=answer), patch.object(app, "_send_text") as send, \
                    patch.object(app, "_avail_request", return_value=77) as avail, \
                    patch.object(tg, "photo_bytes", return_value=b""), \
                    patch.object(b.llm, "classify_image", return_value="букет"):
                c = self.client + str(i)
                buf = {"photos": ["fake"], "texts": ["Соберете такой на сегодня"]}
                app._photo_question(c, buf)
                self.check_menu(send.call_args.args[1])
                avail.assert_not_called()
                buf = app._photo_buf(c)
                buf["texts"].append(answer)
                app._photo_question(c, buf)
                if answer in ("3", "другое"):
                    self.assertEqual(send.call_args.args[1], b.OTHER_CITY_Q)
                    avail.assert_not_called()
                    buf = app._photo_buf(c)
                    buf["texts"].append("Юца")
                    app._photo_question(c, buf)
                avail.assert_called_once()
                self.assertEqual(avail.call_args.args[3]["q"], "Соберете такой на сегодня")
                self.assertEqual(db.get_city(c), city)
                self.assertEqual(db.get_setting("delivery_town:" + c) or "", town)
                self.assertNotIn(MENU, send.call_args.args[1])
                self.assertFalse(app._photo_buf(c))

    def test_photo_already_known_or_in_caption(self):
        for i, caption in enumerate(("Хочу такой", "Хочу такой в Юцу")):
            with self.subTest(caption=caption), patch.object(app, "_send_text") as send, \
                    patch.object(app, "_avail_request", return_value=77) as avail, \
                    patch.object(tg, "photo_bytes", return_value=b""), \
                    patch.object(b.llm, "classify_image", return_value="букет"):
                c = self.client + str(i)
                if i == 0:
                    db.set_city(c, "Пятигорск")
                app._photo_question(c, {"photos": ["fake"], "texts": [caption]})
                avail.assert_called_once()
                self.assertNotIn(MENU, send.call_args.args[1])
                self.assertEqual(db.get_city(c), "Пятигорск")
                if i:
                    self.assertEqual(db.get_setting("delivery_town:" + c), "Юца")

    def test_photo_invalid_answer_does_not_send_request(self):
        with patch.object(app, "_send_text") as send, patch.object(app, "_avail_request") as avail:
            buf = {"photos": ["fake"], "texts": ["Соберете такой на сегодня"]}
            app._photo_question(self.client, buf)
            for answer in ("3", "4", "Москва"):
                buf = app._photo_buf(self.client)
                buf["texts"].append(answer)
                app._photo_question(self.client, buf)
                avail.assert_not_called()
                self.assertTrue(app._photo_buf(self.client))
            self.assertIn("Москва", send.call_args.args[1])
            self.check_menu(send.call_args.args[1])
            self.assertIsNone(db.get_city(self.client))
