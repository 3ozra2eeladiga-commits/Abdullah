"""Run in a separate process: python -m unittest discover -s tests -p test_flower_reliability.py"""
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import brain, catalog as mod, db, telegram_bot as tg


class Reliability(unittest.TestCase):
    def setUp(self):
        self.cats = mod.Catalogs()
        self.a, self.b = self.cats.city_names[:2]
        self.c = self.cats.get_city(self.a)

    def source(self, path):
        if path == mod.SOURCES[0][1]:
            return [dict(id="ab1234-xyz", title="Розы №600", amount=3300, logo="photo")]
        return {"it": []} if "/it/" in path else []

    def test_isolation(self):
        for i in range(100):
            db.set_city(str(i), str(i))
            db.link_staff_message("staff", i, str(i))
        def verify(i):
            key = str(i % 100)
            self.assertEqual(db.get_city(key), key)
            self.assertEqual(db.client_for_staff_message("staff", i % 100), key)
        with ThreadPoolExecutor(12) as pool:
            list(pool.map(verify, range(3000)))

    def test_budget_and_city(self):
        with patch.object(self.c, "_fetch", side_effect=self.source):
            self.c.refresh()
        self.assertIsNotNone(self.cats.find_by_number(600, self.a))
        self.assertIsNone(self.cats.find_by_number(600, self.b))
        self.assertIsNone(self.cats.find_by_id("ab1234-xyz", self.b))
        self.assertIsNone(self.cats.get("ab1234", self.b))
        for text, amount in [("до 2,5 тысячи",2500),("до 2.5к",2500),("до 3 000",3000),
                             ("не дороже 3000",3000),("от 2 до 3 тысяч",3000),("2-3к",3000)]:
            self.assertEqual(mod._budget(text), amount)
            self.assertFalse(self.c.relevant_items(text))
        self.assertTrue(self.c.relevant_items("до 3300"))
        self.assertIsNone(mod._budget("на 101 розу"))

    def test_refresh(self):
        with patch.object(self.c, "_fetch", side_effect=self.source):
            self.c.refresh()
        self.assertFalse(self.c.stale)
        ts = self.c.loaded_at
        for failure in (TimeoutError(), ValueError()):
            with patch.object(self.c, "_fetch", side_effect=failure):
                self.c.refresh()
            self.assertTrue(self.c.stale)
            self.assertEqual(self.c.loaded_at, ts)
            self.assertTrue(self.c.get("ab1234"))
        with patch.object(self.c, "_fetch", return_value=[dict(id="ab1234", amount="bad")]), \
             patch.object(self.cats.get_city(self.b), "_fetch", side_effect=self.source):
            self.cats.refresh()
        self.assertFalse(self.cats.get_city(self.b).stale)
        with patch.object(self.c, "_fetch", side_effect=self.source):
            self.c.ensure_fresh()
        self.assertFalse(self.c.stale)

    def test_no_network_in_prompt(self):
        with patch.object(mod.requests, "get") as get:
            brain.system_prompt([], self.a)
            get.assert_not_called()

    def test_after_two_identical_clarifications_offers_florist(self):
        client = "dana-82-repeat"
        question = "Подскажите, пожалуйста, на какую сумму подобрать букет? 🌸"
        db.set_city(client, self.a)

        def duplicate(_, incoming, from_staff=False, quote=""):
            db.add_message(client, "user", incoming)
            db.add_message(client, "assistant", question)
            return brain.Reply(text=question, city=self.a)

        with patch.object(brain, "_respond", side_effect=duplicate):
            self.assertEqual(brain.respond(client, "Не знаю").text, question)
            self.assertEqual(brain.respond(client, "Я не понял").text, question)
            reply = brain.respond(client, "Повторите ещё раз")

        self.assertIn("повторяю один и тот же вопрос", reply.text)
        self.assertIn("напишите «флорист»", reply.text)
        self.assertEqual(db.get_setting(f"lastq:{client}"), reply.text)

    def test_retry(self):
        for oid, failure in enumerate([TimeoutError(), None], 1):
            key = f"outbox:{oid}"
            db.set_setting(f"ostatus:{oid}", "check")
            def send(chat, *args, **kwargs):
                if chat == "first":
                    if failure:
                        raise failure
                    return None
                return {"message_id": 123}
            with patch.object(tg, "staff_chats", return_value=["first","second"]), \
                 patch.object(tg, "_schedule"), patch.object(tg, "send", side_effect=send):
                tg.notify_staff_order("tester", [], "test", order_id=oid)
                tg._dispatch_order(key)
                job = json.loads(db.get_setting(key))
                self.assertEqual(job["pending"], ["first"])
                self.assertEqual(db.client_for_staff_message("second", 123), "tester")
                job["due"] = 0
                db.set_setting(key, json.dumps(job))
                with patch.object(tg, "send", return_value={"message_id":124}) as retry:
                    tg._dispatch_order(key)
                    tg._dispatch_order(key)
                    self.assertEqual(retry.call_count, 1)
                    self.assertEqual(retry.call_args.args[0], "first")
                    self.assertIsNone(db.get_setting(key))
