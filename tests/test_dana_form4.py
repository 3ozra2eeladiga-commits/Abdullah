"""Способ получения зависит от пункта назначения, а не от города магазина."""
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import brain as b, db


class TownDelivery(unittest.TestCase):
    def setUp(self):
        self.client = "tg:form4_" + self._testMethodName
        for obj, attr, options in [
            (b, "_closed_now_note", dict(return_value="")),
            (b.llm, "complete", dict(side_effect=AssertionError("unexpected AI"))),
        ]:
            p = patch.object(obj, attr, **options)
            p.start()
            self.addCleanup(p.stop)

    def choose(self, town):
        b.respond(self.client, town)
        db.set_setting("chosen:" + self.client, "photo:example")
        db.add_message(self.client, "user", "Этот букет на завтра")
        city = db.get_city(self.client)
        self.assertEqual(b._client_town(self.client, city), town)
        return city

    def test_vinsady(self):
        city = self.choose("Винсады")
        known = b._known_order(self.client)
        q = b._next_question(["Винсады", "Этот букет на завтра"], city, known)
        self.assertIn("адрес", q.lower())
        self.assertNotIn("самовывоз", q.lower())
        self.assertEqual(known.get("получение"), "доставка")
        self.assertIn("way", b._known_keys(["Винсады"], city, known))
        order = b._apply_client_state({"товары": [{"название": "Розы"}]}, self.client, city)
        self.assertEqual(order.get("получение"), "доставка")
        self.assertNotEqual(b._order_missing(order, "Винсады", self.client), b.WAY_Q)

    def test_other_store_route_and_model_fallback(self):
        city = self.choose("Змейка")
        self.assertEqual(city, "Минеральные Воды")
        reply = b.Reply(text=b.WAY_Q, city=city)
        with patch.object(b, "_respond_flow", return_value=reply):
            self.assertIn("адрес", b.respond(self.client, "Да").text.lower())

    def test_store_cities_keep_both_options(self):
        for city in ("Пятигорск", "Минеральные Воды"):
            db.set_city(self.client, city)
            b._save_draft(self.client, {"получение": "доставка"})
            self.assertEqual(b._next_question(["На завтра"], city, b._known_order(self.client)), b.WAY_Q)

    def test_explicit_pickup(self):
        city = self.choose("Винсады")
        db.add_message(self.client, "user", "Сам заберу")
        self.assertNotEqual(b._known_order(self.client).get("получение"), "доставка")
        order = b._apply_client_state({"получение": "самовывоз"}, self.client, city)
        self.assertEqual(order["получение"], "самовывоз")
