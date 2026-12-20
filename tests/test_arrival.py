"""Pickup ETAs are requests, never evidence that a bouquet is ready."""
import datetime
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import brain as b, db


class Arrival(unittest.TestCase):
    def setUp(self):
        self.c = "tg:eta_" + self._testMethodName
        self.city = "Пятигорск"
        self.clock = self.enterContext(patch.object(b.datetime, "datetime", wraps=datetime.datetime))
        self.now(21, 37)
        self.model = self.enterContext(patch.object(b.llm, "complete", return_value="Открытку добавим?"))

    def now(self, hh, mm):
        self.clock.now.return_value = datetime.datetime(2026, 12, 20, hh, mm, tzinfo=b._MSK)

    def pickup(self, branch=0, day="сегодня", chosen=True):
        db.set_city(self.c, self.city)
        db.add_message(self.c, "user", "Самовывоз " + day)
        if branch is not None:
            shop = b._shop_full(b._city_shops(self.city)[branch][0])
            db.set_setting("pickup_shop:" + self.c, shop)
        if chosen:
            db.set_setting("chosen:" + self.c, "demo")
        db.add_message(self.c, "assistant", b.PICKUP_TIME_Q)
        db.set_setting("lastq:" + self.c, b.PICKUP_TIME_Q)

    def say(self, text):
        reply = b.respond(self.c, text)
        self.assertFalse(reply.order or reply.question or reply.handoff)
        self.model.assert_not_called()
        return reply.text

    def times(self):
        users = [m["content"] for m in db.history(self.c, 30) if m["role"] == "user"]
        return b._latest_date(users), b._pickup_time(users)

    def test_arrival_fixed_at_message_time(self):
        self.pickup(day="")
        db.set_setting("asap:" + self.c, "1")
        text = self.say("Через 20 минут буду")
        self.assertIn("21:57", text)
        self.assertIn("22:00", text)
        self.assertIn("флорист", text.lower())
        self.now(21, 39)
        order = b._apply_client_state({"получение": "самовывоз"}, self.c, self.city)
        self.assertEqual((order["дата"], order["время"]), ("сегодня", "21:57"))

    def test_ask_for_eta_before_closing(self):
        self.pickup(1)
        text = self.say("Я уже в машине")
        self.assertIn("22:00", text)
        self.assertIn("Украинская", text)
        self.assertIn("?", text)
        self.assertEqual(self.times()[1], "")
        self.assertIn("21:47", self.say("Через 10 мин"))
        self.assertEqual(self.times(), ("сегодня", "21:47"))
        self.assertIn("телефон", db.get_setting("lastq:" + self.c))

    def test_on_the_road_keeps_known_time_and_contact_question(self):
        self.pickup(day="сегодня в 21:50")
        db.add_message(self.c, "assistant", b.PICKUP_CONTACT_Q)
        db.set_setting("lastq:" + self.c, b.PICKUP_CONTACT_Q)
        text = self.say("Я уже в пути")
        self.assertNotIn("Когда", text)
        self.assertIn("телефон", text)
        self.assertEqual(self.times(), ("сегодня", "21:50"))

    def test_pending_order_needs_explicit_correction(self):
        self.pickup(day="сегодня в 21:40")
        pending = {"получение": "самовывоз", "дата": "сегодня", "время": "21:40"}
        db.set_pending_order(self.c, pending)
        text = self.say("Я через 10 минут буду")
        self.assertIn("21:47", text)
        self.assertEqual(db.get_pending_order(self.c), pending)
        self.assertEqual(self.times(), ("сегодня", "21:40"))

    def test_unchanged_pending_time_does_not_repeat_question(self):
        self.pickup(day="сегодня в 21:47")
        pending = {"получение": "самовывоз", "дата": "сегодня", "время": "21:47"}
        db.set_pending_order(self.c, pending)
        text = self.say("Подъеду через 10 минут")
        self.assertIn("21:47", text)
        self.assertNotRegex(text, "поменять|напишите|[?]")
        self.assertEqual(db.get_pending_order(self.c), pending)

    def test_no_bouquet_no_checkout(self):
        self.pickup(chosen=False)
        text = self.say("Я уже еду, через десять минут буду")
        self.assertIn("21:47", text)
        self.assertIn("цветы", text)
        self.assertNotRegex(text, "телефон|открытк|итого")
        self.assertFalse(db.get_setting("chosen:" + self.c))

    def test_choose_branch_keeping_eta(self):
        self.pickup(None)
        text = self.say("Через 15 минут подъеду")
        self.assertTrue(text.startswith(b.PICKUP_Q_HEAD))
        self.assertIn("Орджоникидзе", text)
        self.assertIn("Украинская", text)
        self.assertFalse(db.get_setting("pickup_shop:" + self.c))
        self.assertEqual(self.times(), ("сегодня", "21:52"))

    def test_at_closing_is_not_a_promise(self):
        self.pickup()
        text = self.say("Буду через 23 минуты")
        self.assertIn("22:00", text)
        self.assertIn("закры", text.lower())
        self.assertNotIn("Записала", text)
        self.assertEqual(self.times()[1], "")

    def test_after_closing_no_eta_stored(self):
        self.city = "Минеральные Воды"
        self.now(19, 53)
        self.pickup(None)
        text = self.say("Я приеду через 10 минут")
        self.assertIn("20:00", text)
        self.assertIn("20:03", text)
        self.assertNotIn("22:00", text)
        self.assertEqual(self.times()[1], "")

    def test_early_branch(self):
        self.now(7, 25)
        self.pickup(0)
        self.assertIn("07:35", self.say("Буду минут через десять"))
        self.assertEqual(self.times()[1], "07:35")

    def test_closed_branch_in_same_city(self):
        self.now(7, 25)
        self.pickup(1)
        self.assertIn("08:00", self.say("Я подъеду через десять минут"))
        self.assertEqual(self.times()[1], "")

    def test_existing_future_date_is_preserved(self):
        self.pickup(day="завтра в 10:00")
        text = self.say("Буду через 10 минут")
        self.assertIn("завтра", text.lower())
        self.assertIn("?", text)
        self.assertEqual(self.times(), ("завтра", "10:00"))

    def test_no_midnight_wrap(self):
        self.now(23, 55)
        self.pickup()
        self.assertIn("закры", self.say("Через 15 минут буду").lower())
        self.assertEqual(self.times()[1], "")

    def test_followup_uses_question_without_arrival_info(self):
        self.pickup()
        db.set_setting("contacts:" + self.c, '{"me_name":"Анна","me_phone":"89000000000","pickup":true}')
        db.set_setting("nocard:" + self.c, "1")
        db.add_message(self.c, "user", "Анна 89000000000")
        text = self.say("Буду через 10 минут")
        self.assertIn(b.ALMOST_DONE_Q, text)
        self.assertEqual(db.get_setting("lastq:" + self.c), b.ALMOST_DONE_Q)
        order = {"товары": [{"название": "Букет", "код": "demo", "цена": 1500}],
                 "получение": "самовывоз", "город": self.city, "заказчик": "Анна, 89000000000"}
        with patch.object(b, "_extract_order", return_value=order) as extract:
            reply = b.respond(self.c, "Да")
        extract.assert_called()
        self.assertNotIn(b.ALMOST_DONE_Q, reply.text)
        self.assertIn("21:47", reply.text)
        self.assertIn("Всё верно?", reply.text)
        self.assertFalse(reply.order)

    def test_traffic_correction_uses_new_arrival_not_previous_time(self):
        self.pickup(1)
        self.assertIn("21:52", self.say("Я уже еду, буду минут через 15"))
        self.now(21, 38)
        text = self.say("Я в пробке, задержусь, буду через 20 мин")
        self.assertIn("21:58", text)
        self.assertIn("Украинская", text)
        self.assertNotIn("21:52", text)
        self.assertEqual(self.times(), ("сегодня", "21:58"))

    def test_arrival_question_is_not_a_change(self):
        self.pickup(day="сегодня в 21:40")
        text = self.say("Успею, если буду через 15 минут?")
        self.assertIn("21:52", text)
        self.assertIn("22:00", text)
        self.assertIn("флорист", text.lower())
        self.assertNotRegex(text, "Ориентируюсь|Записала|успеете|телефон|[?]")
        self.assertEqual(self.times(), ("сегодня", "21:40"))

    def test_do_not_guess_uncertain_or_negated_arrival(self):
        for phrase in ("Наверное, буду через 15 минут", "Не буду через 10 мин",
                       "Опоздаю на 15 минут", "Я не успею, задержусь", "Через 10 мин не успею",
                       "Буду не через 20 минут", "А если через 15 минут буду",
                       "Я через 10 минут буду, успею?"):
            with self.subTest(phrase=phrase):
                self.c += "x"
                self.pickup(day="сегодня в 21:41")
                text = self.say(phrase)
                self.assertIn("22:00", text)
                self.assertRegex(text, "получится подъехать|напишите новое")
                self.assertNotIn("Ориентируюсь", text)
                self.assertEqual(self.times(), ("сегодня", "21:41"))

    def test_traffic_crossing_close_never_changes_previous_time(self):
        self.city = "Минеральные Воды"
        self.now(19, 53)
        self.pickup(day="сегодня в 19:59")
        text = self.say("В пробке! Буду через 15 минут")
        self.assertIn("20:08", text)
        self.assertIn("20:00", text)
        self.assertEqual(self.times(), ("сегодня", "19:59"))

    def test_question_before_opening_uses_selected_shop(self):
        self.pickup(1, day="")
        self.now(7, 18)
        text = self.say("А если через 15 минут буду?")
        self.assertIn("08:00", text)
        self.assertNotIn("07:30", text)
        self.assertEqual(self.times(), ("", ""))
