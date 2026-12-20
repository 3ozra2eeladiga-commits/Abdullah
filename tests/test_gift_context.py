"""Recipient availability and surprise preferences in a synthetic delivery."""
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain as b, db


class RecipientContext(unittest.TestCase):
    def setUp(self):
        self.c = "tg:gift_" + self._testMethodName
        self.city = "Пятигорск"
        db.set_city(self.c, self.city)
        db.set_setting("chosen:" + self.c, "demo")
        db.add_message(self.c, "user", "Доставка на завтра")
        self.ai = self.enterContext(patch.object(b.llm, "complete", return_value="Открытку добавим?"))

    def say(self, text):
        reply = b.respond(self.c, text)
        self.assertFalse(reply.handoff or reply.question or reply.order)
        self.assertFalse(db.get_pending_order(self.c))
        self.ai.assert_not_called()
        return reply.text

    def test_work_is_not_an_address_or_permission_to_call(self):
        msg = self.say("Она сейчас на работе")
        self.assertIn("интервал", msg.lower())
        self.assertNotIn("дату", msg)
        self.assertNotIn("адрес", msg)
        self.assertFalse(db.get_setting("notime:" + self.c))
        self.assertFalse(db.get_setting("call_before:" + self.c))
        self.assertFalse(b._has_address(["Она сейчас на работе"]))

    def test_time_already_known(self):
        db.add_message(self.c, "user", "С 15:00 до 16:00")
        msg = self.say("Получатель на работе")
        self.assertIn("15:00", msg)
        self.assertNotIn("?", msg)

    def test_recipient_call_already_delegated(self):
        db.set_setting("notime:" + self.c, "1")
        self.assertIn("позвонить", self.say("Она на работе"))
        self.say("С 10 до 12")
        self.assertIn("10:00", db.get_setting("recipient_hours:" + self.c))

    def test_customer_first_keeps_gift_separate_from_anonymity(self):
        self.assertIn("сначала", self.say("Не хочу испортить сюрприз").lower())
        self.assertFalse(db.get_setting("surprise:" + self.c))
        self.assertIn("чат", self.say("Сначала мне в чат"))
        order = b._apply_client_state({"получение":"доставка"}, self.c, self.city)
        self.assertIn("сначала", b._order_summary(order).lower())
        with patch.object(db, "order_no", return_value=1), patch.object(db, "order_day", return_value="завтра"):
            card = app._format_order(1, self.c, b.Reply(order=order))
        self.assertIn("сначала", card.lower())
        self.assertNotIn("_сюрприз", order)
        self.assertNotIn("сначала", b._order_summary(dict(order, получение="самовывоз")).lower())
        b.start_new_order(self.c)
        again = b._apply_client_state({"получение":"доставка"}, self.c, self.city)
        self.assertFalse(again.get("_gift_contact"))

    def test_ambiguous_yes_is_not_a_call_permit(self):
        self.say("Это сюрприз")
        self.assertIn("кому", self.say("Да").lower())
        self.assertFalse(db.get_setting("call_before:" + self.c))
        self.assertFalse(b._contacts(self.c).get("gift_contact"))
        self.say("Можно позвонить ей")
        order = b._apply_client_state({"получение":"доставка"}, self.c, self.city)
        self.assertIn("цвет", b._order_summary(order).lower())
        self.assertFalse(db.get_setting("call_before:" + self.c))

    def test_no_invented_permission(self):
        order = b._apply_client_state({"получение":"доставка","_gift_contact":"recipient"}, self.c, self.city)
        self.assertFalse(order.get("_gift_contact"))

    def test_pickup_and_inscriptions_untouched(self):
        db.add_message(self.c, "user", "Нет, лучше самовывоз")
        with patch.object(b, "_respond", return_value=b.Reply(text="Прежний шаг")):
            self.assertEqual(self.say("Она на работе"), "Прежний шаг")
            db.set_setting("cardstep:" + self.c, "ask")
            self.assertEqual(self.say("Это сюрприз"), "Прежний шаг")

    def test_contact_customer_before_call_for_missing_address(self):
        self.say("Это сюрприз")
        self.say("Напишите сначала мне")
        order = b._apply_client_state({"получение": "доставка"}, self.c, self.city)
        order.update({"адрес": "узнать у получателя", "_время_у_получателя": True, "_recipient_hours": "10–12"})
        with patch.object(db, "order_no", return_value=1), patch.object(db, "order_day", return_value="завтра"):
            card = app._format_order(1, self.c, b.Reply(order=order))
        self.assertIn("После согласования с заказчиком", card)
        self.assertNotIn("☎️ Позвонить", card)
        self.assertIn("После вашего согласия", b._order_summary(order))

    def test_one_message_gives_chat_preference_without_second_prompt(self):
        text = self.say("Это сюрприз, сначала напишите мне в чат")
        self.assertIn("сначала", text.lower())
        self.assertNotIn(b.gift_context.ASK, text)
        self.assertEqual(b._contacts(self.c).get("gift_contact"), "chat")
        self.assertEqual(db.get_setting("chosen:" + self.c), "demo")

    def test_one_message_allows_call_but_not_disclosure(self):
        text = self.say("Это сюрприз, можно позвонить ей, только не говорите про цветы")
        self.assertIn("цветы", text)
        order = b._apply_client_state({"получение": "доставка"}, self.c, self.city)
        self.assertEqual(order.get("_gift_contact"), "recipient")
        self.assertFalse(order.get("_call_before"))
        self.assertFalse(order.get("_сюрприз"))

    def test_recipient_call_is_revocable_after_other_question(self):
        self.say("Это сюрприз")
        self.say("Можно позвонить ей")
        self.assertEqual(b._contacts(self.c).get("gift_contact"), "recipient")
        db.set_setting("lastq:" + self.c, b.TIME_Q)
        db.add_message(self.c, "assistant", b.TIME_Q)
        text = self.say("Нет, ей пока не звоните")
        self.assertIn("не звон", text.lower())
        order = b._apply_client_state({"получение": "доставка", "_gift_contact": "recipient"}, self.c, self.city)
        self.assertEqual(order.get("_gift_contact"), "chat")
        self.assertIn("сначала", b._order_summary(order).lower())
        self.assertIn(b.TIME_Q, text)

    def test_asking_if_call_possible_is_not_consent(self):
        text = self.say("Это сюрприз. Можно позвонить ей?")
        self.assertIn("?", text)
        self.assertFalse(b._contacts(self.c).get("gift_contact"))
        self.say("Ей не звоните, сначала мне в чат")
        self.assertEqual(b._contacts(self.c).get("gift_contact"), "chat")

    def test_chat_choice_scope(self):
        for phrase in ("Сначала напишите мне", "Можно позвонить ей", "Это сюрприз, звоните ей и добавьте розы",
                       "На открытке напишите «Это сюрприз, звоните ей»"):
            self.assertIsNone(b.gift_context.clarify(self.c, self.city, phrase))
        self.assertFalse(b._contacts(self.c).get("gift_contact"))

    def test_explicit_correction_to_chat_keeps_other_contacts(self):
        db.set_setting("contacts:" + self.c, '{"me_name":"Анна","gift_contact":"recipient"}')
        self.say("Я передумала, лучше сначала напишите мне")
        self.assertEqual(b._contacts(self.c), {"me_name": "Анна", "gift_contact": "chat"})
        self.say("Нет, можно позвонить ей?")
        self.assertEqual(b._contacts(self.c)["gift_contact"], "chat")

    def test_call_requires_a_clear_target(self):
        self.assertIn("Кому", self.say("Это сюрприз, можно позвонить"))
        self.assertFalse(b._contacts(self.c).get("gift_contact"))
        self.say("Ей пока не надо звонить")
        self.assertEqual(b._contacts(self.c)["gift_contact"], "chat")
