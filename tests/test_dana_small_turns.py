"""Small chat turns must never reopen a search or mutate an order."""
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain, db, reply_guard


class SmallCustomerTurns(unittest.TestCase):
    def setUp(self):
        self.client = "tgb:small_" + self._testMethodName
        self.send = self.enterContext(patch.object(app, "_send_text"))
        self.staff = self.enterContext(patch.object(app, "_ask_staff"))
        self.ai = self.enterContext(patch.object(brain, "respond", return_value=brain.Reply(text="Тест.")))

    def receive(self, text, quote=""):
        app.deliver(self.client, text, quote=quote)
        self.staff.assert_not_called()
        return self.send.call_args.args[1]

    def test_thanks_after_rose_album_with_and_without_earlier_rose_request(self):
        db.set_city(self.client, "Пятигорск")
        db.set_setting(f"shown:{self.client}", "rose50,rose60")
        self.assertIn("номер фото", self.receive("Спасибо"))
        db.add_message(self.client, "user", "Есть розовые розы 50 см?")
        db.set_setting(f"roses:{self.client}", "роза")
        answer = self.receive("Спасибо! 🌸", quote="Розовые розы №1")
        self.assertIn("Пожалуйста", answer)
        self.assertNotRegex(answer, r"флорист|ищу|найду|роз")
        self.ai.assert_not_called()
        self.assertFalse(db.get_setting(f"chosen:{self.client}"))

    def test_thanks_does_not_confirm_or_invalidate_current_summary(self):
        key = f"summary_sent:{self.client}"
        db.set_setting(key, "Ваш букет. Всё верно?")
        self.assertEqual(self.receive("Благодарю!"), "Пожалуйста 🌸")
        self.assertEqual(db.get_setting(key), "Ваш букет. Всё верно?")
        self.ai.assert_not_called()

    def test_hesitation_or_confusion_leaves_draft_and_real_question_alone(self):
        key = f"lastq:{self.client}"
        db.set_setting(key, brain.WAY_Q)
        for text in ("Секунду", "Я ещё выбираю", "Спасибо, подумаю", "Не поняла", "???", "В смысле?", "😊"):
            with self.subTest(text=text):
                self.assertRegex(self.receive(text), r"не торопитесь|что именно уточнить")
                self.assertEqual(db.get_setting(key), brain.WAY_Q)
        self.ai.assert_not_called()

    def test_meaningful_replies_are_not_swallowed(self):
        for text in ("Спасибо, беру №2", "Спасибо, есть пионы?", "Нет, спасибо", "Да, спасибо", "2", "Доставка", "На завтра", "👍"):
            with self.subTest(text=text):
                self.assertIsNone(app._small_customer_turn(self.client, text))
        app.deliver(self.client, "Спасибо, беру №2", quote="2. Букет")
        self.ai.assert_called_once()

    def test_thanks_does_not_send_pending_photos_to_florist(self):
        buf = app._photo_buf(self.client)
        buf["photos"] = ["test-photo"]
        with patch.object(app, "_photo_question") as photo_question:
            self.receive("Спасибо")
            photo_question.assert_not_called()
            self.assertEqual(buf["photos"], ["test-photo"])
        self.ai.assert_not_called()

    def test_model_cannot_promise_a_florist_follow_up_without_a_route(self):
        generated = "Как только флорист ответит, я сразу напишу вам."
        self.assertNotIn("напишу", reply_guard.model_copy(generated, routing=False))
        self.assertEqual(reply_guard.model_copy(generated, routing=True), generated)
