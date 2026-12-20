"""Real conversation entry point, synthetic history and no outgoing traffic."""
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain as b, db, reply_guard


class Conversation(unittest.TestCase):
    def setUp(self):
        self.c = "tgb:help_" + self._testMethodName
        db.set_city(self.c, "Пятигорск")
        self.ai = self.enterContext(patch.object(b.llm, "complete", return_value="Какой букет вас интересует?"))
        self.send = self.enterContext(patch.object(app, "_send_text", return_value=True))
        self.wait = self.enterContext(patch.object(app.telegram_bot, "notify_staff_wait", return_value=[("test", 1)]))
        self.enterContext(patch.object(app.telegram_bot, "call", return_value={"message_id": 1}))
        self.ring = self.enterContext(patch.object(app.telegram_bot, "ring"))
        self.enterContext(patch.object(b, "shops_closed_now", return_value=False))
        self.enterContext(patch.object(b, "_closed_now_note", return_value=""))
        self.enterContext(patch.object(app.threading, "Timer"))

    def say(self, text):
        self.send.reset_mock()
        app.deliver(self.c, text)
        self.send.assert_called_once()
        self.assertFalse(db.last_order_id(self.c))
        return self.send.call_args.args[1]

    def draft(self):
        db.set_setting("chosen:" + self.c, "abc123")
        db.add_message(self.c, "user", "На завтра, тюльпаны")
        db.add_message(self.c, "assistant", "Какой букет нравится?")
        db.add_message(self.c, "user", "Второй")
        db.add_message(self.c, "assistant", b.WAY_Q)
        db.set_setting("lastq:" + self.c, b.WAY_Q)

    def test_struggling_offer_then_yes(self):
        self.draft()
        reply = self.say("Я уже третий раз объясняю, вы меня вообще слышите?!")
        self.assertIn("флорист", reply)
        self.wait.assert_not_called()
        self.assertFalse(db.is_paused(self.c))
        self.assertIn("Передала", self.say("Да, подключите, пожалуйста"))
        self.wait.assert_called_once()
        self.assertIn("тюльпаны", self.wait.call_args.args[1])
        self.assertTrue(db.is_paused(self.c))
        self.ai.assert_not_called()

    def test_refusal_resumes_the_pending_step(self):
        self.draft()
        self.assertIn("флорист", self.say("Я устал повторять"))
        answer = self.say("Нет, давайте с вами")
        self.assertIn("самовывоз", answer.lower())
        self.assertNotIn("Чем помочь", answer)
        self.assertEqual(db.get_setting("chosen:" + self.c), "abc123")
        self.assertIn("магазин", self.say("2").lower())
        self.wait.assert_not_called()

    def test_explicit_refusal_never_calls_staff(self):
        self.draft()
        for refusal in ("Нет, мне не нужен флорист", "Не хочу общаться с оператором",
                        "Не переключайте на оператора", "Не нужен человек", "Не хочу живого человека",
                        "Нет, не передавайте флористу", "Мне не надо звать сотрудника"):
            with self.subTest(refusal=refusal):
                db.add_message(self.c, "assistant", app._OFFER)
                self.assertIn("самовывоз", self.say(refusal).lower())
                self.wait.assert_not_called()
                self.assertFalse(db.is_paused(self.c))

    def test_refusal_without_offer_does_not_trigger_transfer(self):
        self.draft()
        self.assertIn("самовывоз", self.say("Не нужен флорист").lower())
        self.wait.assert_not_called()
        self.assertFalse(db.is_paused(self.c))

    def test_card_text_cannot_trigger_transfer_by_negative_phrase(self):
        self.draft()
        db.set_setting("cardstep:" + self.c, "ask")
        self.assertIn("Не нужен флорист", self.say("Не нужен флорист"))
        self.wait.assert_not_called()
        self.assertFalse(db.is_paused(self.c))

    def test_annoyance_with_answer_keeps_the_answer(self):
        self.draft()
        text = self.say("Вы меня не слышите? Я же сказала, сама заберу!")
        self.assertIn("Украинская", text)
        self.assertNotIn("открытк", text)
        self.assertIn("Орджоникидзе", text)
        self.assertTrue(b._is_pickup(self.c))
        self.assertEqual(db.get_setting("chosen:" + self.c), "abc123")
        self.wait.assert_not_called()

    def test_correction_instead_of_transfer(self):
        self.draft()
        self.assertIn("магазин", self.say("Я уже писал, что сам заберу").lower())
        self.wait.assert_not_called()
        self.assertFalse(db.is_paused(self.c))

    def test_direct_request_requires_receipt(self):
        self.draft()
        self.wait.return_value = []
        self.assertIn("не удалось", self.say("Не хочу общаться с ботом"))
        self.assertFalse(db.is_paused(self.c))
        self.wait.return_value = [("test", 4)]
        self.assertIn("Передала", self.say("Попробуйте ещё раз"))
        self.assertIn("тюльпаны", self.wait.call_args.args[1])
        self.assertTrue(db.is_paused(self.c))

    def test_human_request_preserves_context(self):
        self.draft()
        text = self.say("Я устал повторять, позовите человека")
        self.assertIn("Передала", text)
        self.assertIn("тюльпаны", self.wait.call_args.args[1])
        self.wait.assert_called_once()
        self.ai.assert_not_called()

    def test_identity_is_a_question(self):
        self.draft()
        self.assertIn("на основе ИИ", self.say("Скажите, я с человеком разговариваю или с ботом?"))
        self.wait.assert_not_called()
        self.assertFalse(db.is_paused(self.c))

    def test_repeated_discomfort_has_no_automatic_yes(self):
        self.draft()
        self.assertIn("флорист", self.say("Как же сложно с вами"))
        self.assertIn("флорист", self.say("Я уже устала объяснять"))
        self.wait.assert_not_called()
        self.assertFalse(db.is_paused(self.c))

    def test_failed_complaint_is_not_marked_as_sent(self):
        self.wait.return_value = []
        answer = self.say("После доставки букет завял")
        self.assertIn("не удалось", answer)
        self.assertNotIn("передала", answer.lower())
        self.assertFalse(db.is_paused(self.c))
        self.ring.assert_not_called()
        self.wait.return_value = [("test", 2)]
        self.assertIn("передала", self.say("Да").lower())
        self.assertIn("ЖАЛОБА", self.wait.call_args.args[1])
        self.assertIn("букет завял", self.wait.call_args.args[1])
        self.ring.assert_called_once()

    def test_customer_not_complaining_about_the_dialogue(self):
        for text in ("Букет для менеджера", "Она меня не слышит, мы поссорились",
                     "Нужны живые цветы", "Нет, хочу тюльпаны", "Устала на работе"):
            self.assertFalse(app._support_turn(self.c, text))
        self.wait.assert_not_called()

    def test_repeated_complaint_retries_keep_original_reason(self):
        self.wait.side_effect = TimeoutError()
        self.assertIn("не удалось", self.say("После доставки букет завял"))
        for _ in range(4):
            self.assertIn("не удалось", self.say("Попробуйте ещё раз"))
            self.assertFalse(db.is_paused(self.c))
            self.ring.assert_not_called()
        self.wait.side_effect = None
        self.assertIn("передала", self.say("Да").lower())
        self.assertIn("ЖАЛОБА", self.wait.call_args.args[1])
        self.assertIn("букет завял", self.wait.call_args.args[1])
        self.ring.assert_called_once()

    def test_retry_is_not_consent_to_add_card(self):
        self.draft()
        db.set_setting("cardstep:" + self.c, "ask")
        self.wait.return_value = []
        self.assertIn("не удалось", self.say("После доставки букет завял"))
        self.wait.return_value = [("test", 2)]
        self.assertIn("передала", self.say("Да").lower())
        self.assertIn("ЖАЛОБА", self.wait.call_args.args[1])
        self.assertFalse(db.get_setting("wantcard:" + self.c))

    def test_no_invented_dispatch(self):
        self.ai.return_value = "Курьер уже выехал и скоро будет у вас."
        db.add_message(self.c, "user", "На завтра")
        reply = self.say("Как обстоят дела?")
        self.assertNotIn("уже выехал", reply)
        self.assertIn("флорист", reply)
        self.ai.assert_called_once()
        self.wait.assert_not_called()

    def test_no_invented_guarantees(self):
        for claim in ("Гарантирую, что доставим вовремя.", "Курьер будет у вас ровно в 15:00.",
                      "Заказ уже у курьера.", "Ваш букет собран, можете забирать.", "Букет уже ждёт вас в магазине.",
                      "Когда букет будет готов, вам напишут. Курьер уже выехал. Подойдёт?"):
            with self.subTest(claim=claim):
                reviewed = reply_guard.model_copy(claim, routing=False)
                self.assertNotEqual(reviewed, claim)
                self.assertIn("флорист", reviewed)

    def test_real_question_or_condition_is_not_a_promise(self):
        for text in ("Когда букет будет готов, вам напишет флорист.",
                     "Вы спрашиваете, заказ уже подтверждён?", "Не могу обещать, что доставим к 14:00.",
                     "Пока курьер не выехал, можно уточнить детали у флориста."):
            with self.subTest(text=text):
                self.assertEqual(reply_guard.model_copy(text, routing=False), text)

    def test_model_instructions_match_identity_and_customer_corrections(self):
        prompt = b.system_prompt([], "Пятигорск")
        self.assertNotIn("мягко уйди от ответа", prompt)
        self.assertNotIn("Не выдавай, что ты автомат", prompt)
        self.assertIn("помощник на основе ИИ", prompt)
