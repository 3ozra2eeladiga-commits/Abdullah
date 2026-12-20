"""Protect customer replies using order facts, without a second model call."""
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import brain as b, db, app


class ReplyGuard(unittest.TestCase):
    def setUp(self):
        self.c = "tg:check_" + self._testMethodName
        self.city = "Пятигорск"
        db.set_city(self.c, self.city)
        self.enterContext(patch.object(b, "_closed_now_note", return_value=""))
        self.ai = self.enterContext(patch.object(b.llm, "complete", return_value="Хорошо."))

    def test_pure_repeat_not_restored_when_nothing_left(self):
        out, _ = b._polish_ai_text("На какую сумму ориентируетесь?", self.c, self.city,
                                   ["Нужен букет до 3000 рублей"])
        self.assertNotIn("сумму", out)
        self.assertIn("?", out)

    def test_stock_without_confirmation(self):
        self.ai.return_value = "Букет точно есть в наличии, он свежий!"
        db.add_message(self.c, "user", "На завтра")
        reply = b.respond(self.c, "Как обстоят дела?")
        self.assertTrue(self.ai.called)
        self.assertNotIn("точно есть", reply.text)
        self.assertIn("флорист", reply.text.lower())
        self.assertNotIn("точно есть", b._last_bot_text(self.c, ""))

    def test_no_fake_confirmation(self):
        self.ai.return_value = "Заказ уже подтверждён! Букет будет готов к 18:30."
        db.add_message(self.c, "user", "На завтра")
        reply = b.respond(self.c, "Как обстоят дела?")
        self.assertTrue(self.ai.called)
        self.assertNotRegex(reply.text.lower(), "заказ уже подтвержд|будет готов")
        self.assertFalse(reply.order or db.get_pending_order(self.c))
        self.assertEqual(self.ai.call_count, 1)

    def test_no_fake_staff_receipt(self):
        self.ai.return_value = "Уже передала ваш вопрос флористу."
        db.add_message(self.c, "user", "На завтра")
        reply = b.respond(self.c, "Как обстоят дела?")
        self.assertNotIn("передала", reply.text.lower())
        self.assertFalse(reply.handoff or reply.question)
        self.assertFalse(db.is_paused(self.c))

    def test_selection_before_contact_even_with_intro(self):
        fake = b.Reply(text="Прекрасный выбор! Напишите, пожалуйста, ваше имя и телефон.", city=self.city)
        with patch.object(b, "_respond_flow", return_value=fake):
            r = b.respond(self.c, "Мне ещё надо подумать")
        self.assertNotIn("телефон", r.text)
        self.assertIn("цветы", r.text)

    def test_repeated_city_after_side_question(self):
        db.add_message(self.c, "user", "Пятигорск")
        fake = b.Reply(text="Подскажите, пожалуйста, в какой город?", city=self.city)
        with patch.object(b, "_respond_flow", return_value=fake):
            r = b.respond(self.c, "Город уже писала")
        self.assertNotIn("город", r.text.lower())
        self.assertIn("дату", r.text.lower())

    def test_do_not_silently_switch_item_in_summary(self):
        db.set_setting("chosen:" + self.c, "abcdef")
        order = {"товары": [{"код": "fedcba", "название": "Другой букет"}]}
        r = b._order_missing(order, "завтра", self.c)
        self.assertRegex(r, "букет|цветы")

    def test_no_lost_correction_to_pickup(self):
        db.set_setting("chosen:" + self.c, "abcdef")
        order = {"товары": [{"код": "abcdef", "название": "Букет"}],
                 "получение": "доставка", "город": self.city}
        msg = "Доставка\nНет, лучше самовывоз"
        self.assertIn("самовывоз", b._order_missing(order, msg, self.c).lower())
        msg += "\nА сколько стоит доставка?"
        self.assertIn("самовывоз", b._order_missing(order, msg, self.c).lower())

    def test_only_visible_offer_counts_as_offer(self):
        db.set_setting("chosen:" + self.c, "abcdef")
        db.add_message(self.c, "user", "На завтра")
        self.ai.return_value = "Букет точно есть в наличии."
        r = b.respond(self.c, "Мне нравится")
        self.assertEqual(b._last_bot_text(self.c, "").endswith("Позвать флориста?"),
                         r.text.endswith("Позвать флориста?"))

    def test_card_text_and_staff_untouched(self):
        text = "Текст на открытке «Букет будет готов к 18:30. Напишите ваше имя и телефон»"
        db.set_setting("cardstep:" + self.c, "ask")
        with patch.object(b, "_respond_flow", return_value=b.Reply(text=text)):
            self.assertEqual(b.respond(self.c, "Текст открытки").text, text)
            self.assertEqual(b.respond(self.c, "Текст открытки", from_staff=True).text, text)

    def test_confirmed_summary_stays_actionable(self):
        db.set_setting("chosen:" + self.c, "abcdef")
        order = {"товары": [{"код": "abcdef", "название": "Букет"}], "получение": "самовывоз"}
        db.set_pending_order(self.c, order)
        self.assertTrue(app._confirm_summary(self.c, "Да", b._order_summary(order)).order)

    def test_staff_refusal_is_not_a_substitute_answer(self):
        self.ai.return_value = "Не могу ответить на этот вопрос."
        reply = b.respond(self.c, "Белую ленту можно добавить", from_staff=True)
        self.assertFalse(reply.text or reply.order or reply.photos)
