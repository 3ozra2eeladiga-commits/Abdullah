"""Pickup changes before checkout and readiness questions on an open order."""
import datetime
import json
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain as b, db


class PickupChanges(unittest.TestCase):
    def setUp(self):
        self.c = "tg:changes_" + self._testMethodName
        self.city = "Пятигорск"
        db.set_city(self.c, self.city)
        self.shop, self.other = [b._shop_full(a) for a, _ in b._city_shops(self.city)]
        self.order = {"город": self.city, "получение": "самовывоз", "адрес": self.shop,
                      "дата": "сегодня", "время": "21:55", "доставка_цена": "0",
                      "товары": [{"код": "demo", "название": "Букет", "сумма": 2000}],
                      "сумма_товаров": 2000, "открытка": "нет"}
        now = datetime.datetime(2026, 12, 20, 21, 40, tzinfo=b._MSK)
        clock = self.enterContext(patch.object(b.datetime, "datetime", wraps=datetime.datetime))
        clock.now.return_value = now
        self.enterContext(patch.object(b.llm, "complete", return_value="Открытку добавим?"))
        self.send = self.enterContext(patch.object(app, "_send_text", return_value=True))
        self.staff = self.enterContext(patch.object(app.telegram_bot, "notify_staff_wait", return_value=True))

    def draft(self, pickup=True):
        db.set_setting("chosen:" + self.c, "demo")
        if pickup:
            db.set_setting("pickup_shop:" + self.c, self.shop)
            db.add_message(self.c, "user", "Самовывоз сегодня в 21:55")
        else:
            db.add_message(self.c, "user", "Доставка завтра с 12 до 13")
            self.order.update(получение="доставка", адрес="ул. Ленина, 15", дата="завтра",
                              время="12:00–13:00", доставка_цена="300", _расчёт_доставки={"city": self.city})
            db.set_setting("fare_quote:" + self.c, json.dumps({"city": self.city}))
        b._save_draft(self.c, self.order)
        db.set_pending_order(self.c, self.order)
        shown = b._order_summary(self.order)
        db.set_setting("summary_sent:" + self.c, shown)
        db.set_setting("lastq:" + self.c, "Всё верно?")
        db.add_message(self.c, "assistant", shown)

    def test_private_pickup(self):
        self.draft()
        reply = b.respond(self.c, "Не хочу, чтобы узнали моё имя")
        self.assertIn("конфиденциаль", reply.text.lower())
        self.assertIn("сам", reply.text.lower())
        self.assertNotRegex(reply.text.lower(), "итого|всё верно|напишите|без имени")
        self.assertEqual(db.get_pending_order(self.c), self.order)

    def test_switch_branch(self):
        self.draft()
        r = b.respond(self.c, "Ой, мне на Украинскую")
        self.assertIn(self.other, r.text)
        self.assertIn("наличие", r.text.lower())
        self.assertIn("время", r.text)
        self.assertEqual(self.other, db.get_setting("pickup_shop:" + self.c))
        self.assertEqual(self.other, b._known_order(self.c)["адрес"])
        self.assertEqual(b._known_order(self.c)["товары"], self.order["товары"])
        self.assertFalse(db.get_setting("summary_sent:" + self.c))
        self.assertFalse(r.order)

    def test_delivery_to_pickup(self):
        self.draft(False)
        reply = b.respond(self.c, "Не везите, сам заеду")
        self.assertIn(b.PICKUP_Q_HEAD, reply.text)
        self.assertIn(self.shop, reply.text)
        self.assertIn(self.other, reply.text)
        self.assertFalse(db.get_setting("fare_quote:" + self.c))
        self.assertFalse(db.get_setting("summary_sent:" + self.c))
        self.assertTrue(b._is_pickup(self.c))
        d = b._known_order(self.c)
        self.assertEqual(d["получение"], "самовывоз")
        self.assertEqual(d["товары"], self.order["товары"])
        self.assertFalse(d.get("_расчёт_доставки"))
        self.assertFalse(d.get("адрес"))
        self.assertFalse(d.get("время"))
        self.assertEqual(d.get("доставка_цена", "0"), "0")
        self.assertFalse(reply.order)
        self.assertIn("врем", b.respond(self.c, "2").text.lower())
        self.assertEqual(self.other, db.get_setting("pickup_shop:" + self.c))

    def test_possible_delivery_late(self):
        self.draft()
        reply = b.respond(self.c, "Я не успеваю. Привезёте?")
        self.assertIn("22:00", reply.text)
        self.assertIn("адрес", reply.text)
        self.assertIn("имя", reply.text)
        self.assertIn("телефон", reply.text)
        self.assertEqual(db.get_pending_order(self.c), self.order)
        self.assertTrue(b._is_pickup(self.c))
        self.assertFalse(reply.order)

    def test_possible_delivery_contacts_known(self):
        self.draft()
        db.set_setting("contacts:" + self.c, json.dumps({"to_phone": "89000000000", "to_name": "Анна"}))
        reply = b.respond(self.c, "Не успеваю, привезете?")
        self.assertIn("адрес", reply.text)
        self.assertNotRegex(reply.text.lower(), "телефон|имя|8900")
        self.assertFalse(reply.order)

    def active(self, pickup=True):
        if not pickup:
            self.order["получение"] = "доставка"
        oid = str(db.save_order(self.c, self.order))
        db.set_setting("active_order:" + self.c, oid)
        db.set_setting("ocheck:" + self.c, oid)
        db.set_setting("ostatus:" + oid, "check")

    def test_ready_waits_for_consent(self):
        self.active()
        app.deliver(self.c, "Я уже могу ехать?")
        self.assertIn("готовност", self.send.call_args.args[1].lower())
        self.staff.assert_not_called()
        app.deliver(self.c, "Да")
        self.staff.assert_called_once()
        self.assertIn("Я уже могу ехать?", self.staff.call_args.args[1])
        self.assertIn("№", self.staff.call_args.args[1])
        self.assertFalse(db.get_setting("activeq:" + self.c))

    def test_ready_no(self):
        self.active()
        app.deliver(self.c, "Я уже могу ехать?")
        app.deliver(self.c, "Нет")
        self.staff.assert_not_called()
        self.assertFalse(db.get_setting("activeq:" + self.c))
        self.assertFalse(db.is_paused(self.c))

    def test_other_active_order_unchanged(self):
        self.active(False)
        app.deliver(self.c, "Я уже могу ехать?")
        self.send.assert_called_once_with(self.c, app.ACTIVE_Q)
        self.staff.assert_not_called()

    def test_ready_another_question_not_consent(self):
        self.active()
        app.deliver(self.c, "Я уже могу ехать?")
        app.deliver(self.c, "Можно поменять время?")
        self.staff.assert_not_called()
        self.assertEqual(self.send.call_args.args[1], app.ACTIVE_Q)
        self.assertEqual(db.get_setting("activeq:" + self.c), "Можно поменять время?")

    def test_ready_no_handoff_claim_if_transmission_fails(self):
        self.active()
        self.staff.return_value = False
        app.deliver(self.c, "Я уже могу ехать?")
        app.deliver(self.c, "Да, пожалуйста")
        self.staff.assert_called_once()
        self.assertIn("не удалось", self.send.call_args.args[1].lower())
        self.assertFalse(db.is_paused(self.c))

    def test_question_after_failed_transfer_gets_an_answer(self):
        self.c = "tgb:delivery_question_retry"
        db.set_city(self.c, self.city)
        self.active(False)
        self.staff.return_value = []
        app.deliver(self.c, "Покажите фото моего букета перед отправкой")
        app.deliver(self.c, "1")
        self.assertIn("не удалось", self.send.call_args.args[1].lower())
        self.send.reset_mock()
        app.deliver(self.c, "Уточните, когда будет готов букет?")
        self.send.assert_called_once_with(self.c, app.ACTIVE_Q)

    def test_ambiguous_store_not_changed(self):
        self.draft()
        for question in ("Мне на Украинскую?", "Мне на Украинскую или на Орджоникидзе", "Мне на Украинскую, 5"):
            self.assertIsNone(b._pickup_change(self.c, self.city, question))
        self.assertEqual(db.get_setting("pickup_shop:" + self.c), self.shop)

    def test_switch_does_not_change_submitted_order(self):
        self.draft()
        self.active()
        for request in ("Ой, мне на Украинскую", "Я не успеваю. Привезёте?"):
            self.assertIsNone(b._pickup_change(self.c, self.city, request))
        self.assertEqual(db.get_pending_order(self.c), self.order)

    def test_change_branch_rechecks_unconfirmed_catalog_bouquet(self):
        self.draft()
        db.set_setting("availq:" + self.c, "demo")
        item = {"code": "demo", "title": "Букет", "price": 2000, "stock": None}
        with patch.object(b.catalog, "get", return_value=item), patch.object(b.catalog, "is_addon", return_value=False):
            r = b.respond(self.c, "Ой, мне на Украинскую")
        self.assertEqual(r.avail_item, item)
        self.assertIn(self.other, r.avail_note)
        self.assertIn("время", r.avail_note)
        self.assertFalse(r.order)
