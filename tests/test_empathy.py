import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import brain, db
from bot.empathy import empathy_reply


class Empathy(unittest.TestCase):
    def setUp(self):
        self.client = "tg:empathy_" + self._testMethodName
        self.city = "Пятигорск"
        db.set_city(self.client, self.city)

    def turn(self, text):
        reply = empathy_reply(self.client, self.city, text)
        db.add_message(self.client, "user", text)
        if reply:
            db.add_message(self.client, "assistant", reply)
        return reply

    def show(self):
        db.set_setting(f"photo_batch:{self.client}", "aaa111,bbb222")
        db.add_message(self.client, "assistant", "Какой нравится? Напишите номер фото.")

    def test_suggest_only_after_consent(self):
        first = self.turn("Мы поссорились, хочу помириться")
        self.assertIn("нежный букет", first)
        self.assertNotIn("Мне жаль", first)
        second = self.turn("Да, пожалуйста!")
        self.assertIn("Мне жаль", second)
        self.assertIn("день", second)
        self.assertIsNone(self.turn("Да"))
        for key in ("addons", "wantcard", "cardstep", "cardtext", "chosen"):
            self.assertFalse(db.get_setting(f"{key}:{self.client}"))
        self.assertFalse(db.get_pending_order(self.client))

    def test_declined_wording(self):
        self.city = None
        self.turn("Поругалась с мамой, хочу извиниться 😔")
        self.assertEqual(self.turn("нет, спасибо"), "Хорошо, тогда выберем цветы.\n" + brain.SHORT_CITY)
        self.assertFalse(db.get_setting(f"nocard:{self.client}"))

    def test_incoming_after_greeting(self):
        client = self.client + "_new"
        self.enterContext(patch.object(brain, "_closed_now_note", return_value=""))
        with patch.object(brain.llm, "complete", side_effect=AssertionError("unexpected AI")):
            brain.respond(client, "Привет")
            offer = brain.respond(client, "Мы поссорились")
            self.assertIn("Подсказать", offer.text)
            reply = brain.respond(client, "Да, подскажи")
            self.assertIn("Мне жаль", reply.text)
            self.assertIn(brain.SHORT_CITY, reply.text)
            self.assertFalse(reply.order or reply.photos or db.get_setting(f"addons:{client}"))
            self.assertFalse(db.get_setting(f"cardstep:{client}"))
            self.assertEqual(len(db.history(client, 10)), 6)

    def test_doubt_only_after_showing_flowers(self):
        self.assertIsNone(self.turn("Ну, вроде красиво…"))
        self.show()
        with patch.object(brain.llm, "complete", side_effect=AssertionError("unexpected AI")):
            answer = brain.respond(self.client, "Ну, вроде красиво…").text
        self.assertIn("поярче", answer)
        self.assertIn("понежнее", answer)
        self.assertFalse(db.get_setting(f"chosen:{self.client}"))

    def test_mixed_requests_and_complaints(self):
        self.show()
        for text in ("Вроде красиво, беру 2", "Хочу помириться, закажу первый",
                     "Мы поссорились, хочу помириться. До 2000", "Цветы завяли, хочу жаловаться",
                     "Ну вроде красиво, но вы опоздали", "да", "нет", "Текст открытки: хочу помириться"):
            self.assertIsNone(self.turn(text), text)

    def test_checkout_and_orders_take_priority(self):
        self.show()
        for key in ("cardstep", "chosen", "editorder", "active_order"):
            db.set_setting(f"{key}:{self.client}", "ask")
            self.assertIsNone(self.turn("Мы поссорились"))
            self.assertIsNone(self.turn("Вроде красиво"))
            db.del_setting(f"{key}:{self.client}")
        db.set_pending_order(self.client, {"город": self.city})
        self.assertIsNone(self.turn("Не могу выбрать"))
        db.clear_pending_order(self.client)
        db.save_order(self.client, {"город": self.city})
        self.assertIsNone(self.turn("Не могу выбрать"))

    def test_unrelated_question_after_album(self):
        self.show()
        db.add_message(self.client, "assistant", "К какому времени подготовить букет?")
        self.assertIsNone(self.turn("Я не уверена"))

    def test_from_vague_doubt_to_specific_reason(self):
        self.show()
        with patch.object(brain.llm, "complete", side_effect=AssertionError("unexpected AI")):
            brain.respond(self.client, "Ну, вроде красиво…")
            answer = brain.respond(self.client, "Просто как-то слишком ярко").text
            self.assertIn("спокойн", answer)
            self.assertEqual(answer.count("?"), 1)
            self.assertNotIn("поярче", answer)
            self.assertFalse(db.get_setting(f"chosen:{self.client}"))

    def test_specific_reasons_require_real_selection_context(self):
        for text, expected in (("Красиво, но дороговато", "подешевле"),
                               ("Не знаю, понравится ли ей", "нравятся"),
                               ("Слишком яркий", "спокойн")):
            with self.subTest(text=text):
                db.add_message(self.client, "assistant", "На какой день нужен букет?")
                self.assertIsNone(empathy_reply(self.client, self.city, text))
                self.show()
                answer = empathy_reply(self.client, self.city, text)
                self.assertIsNotNone(answer)
                self.assertIn(expected, answer)
                self.assertEqual(answer.count("?"), 1)
                self.assertFalse(db.get_setting(f"chosen:{self.client}"))

    def test_apology_with_a_simple_draft(self):
        with patch.object(brain.llm, "complete", side_effect=AssertionError("unexpected AI")):
            offer = brain.respond(self.client, "Я накосячил, хочу извиниться").text
            self.assertIn("открытки", offer)
            answer = brain.respond(self.client, "Да, только без пафоса").text
            self.assertIn("Прости", answer)
            self.assertNotIn("поссорились", answer)
            self.assertIn("день", answer)
            self.assertFalse(db.get_setting(f"addons:{self.client}"))
            self.assertFalse(db.get_setting(f"cardstep:{self.client}"))

    def test_specificity_over_sentiment(self):
        self.show()
        for text in ("Дороговато, до 3000 есть?", "Дороговато, но беру второй",
                     "Слишком яркий, позовите флориста", "Красиво, но цветы завяли",
                     "На открытке напишите «Прости»", "Покажите другие варианты"):
            self.assertIsNone(empathy_reply(self.client, self.city, text), text)
        self.assertIsNone(empathy_reply(self.client, "Минеральные Воды", "Дороговато"))
        db.set_setting(f"photo_retry:{self.client}", "aaa111")
        self.assertIsNone(empathy_reply(self.client, self.city, "Слишком ярко"))
