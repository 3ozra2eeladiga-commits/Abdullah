"""Подборка с проверенным порядком фото, без обращений к модели и отправки сообщений."""
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import brain, catalog, db
from bot.advice import suggest


class Advice(unittest.TestCase):
    def setUp(self):
        self.client = "tg:advice_" + self._testMethodName
        self.city = "Пятигорск"
        db.set_city(self.client, self.city)
        self.cc = catalog.Catalog("mock")
        self.enterContext(patch.dict(brain.catalog.by_city, {self.city: self.cc}))
        self.enterContext(patch.object(brain.llm, "complete", side_effect=AssertionError("unexpected AI")))
        items = [("Нежный букет из пионов", 900), ("Яркие красные розы", 1200),
                 ("Белые пионы", 1900), ("Нежные тюльпаны", 2200)]
        for i, (name, price) in enumerate(items):
            code = f"{i:06x}"
            self.cc.by_code[code] = dict(code=code, title=name, price=price, stock=None,
                                         images=["mock"], description="Нежные оттенки" if i == 2 else "")
        self.cc.sections = [(catalog.SOURCES[1][0], list(self.cc.by_code.values()))]
        self.set("album_all", "000000,000001,000002,000003")
        self.set("photo_batch", "000001,000002,000003")
        self.question = "А ты бы какой выбрала?"

    def set(self, key, value):
        db.set_setting(f"{key}:{self.client}", value)

    def advice(self, *messages):
        for m in messages:
            db.add_message(self.client, "user", m)
        return suggest(self.client, self.city, self.question)

    def test_request_after_second_album_is_not_a_choice(self):
        db.add_message(self.client, "user", "Она любит нежные оттенки, до 2000")
        db.add_message(self.client, "assistant", "Какой вариант вам понравился?")
        result = brain.respond(self.client, self.question)
        self.assertIn("фото №3", result.text)
        self.assertIn("Белые пионы", result.text)
        self.assertIn("1 900 ₽", result.text)
        self.assertIn("нежн", result.text)
        self.assertFalse(result.order or result.photos or result.avail_item)
        self.assertFalse(db.get_setting("chosen:" + self.client))
        self.assertFalse(db.get_pending_order(self.client))
        self.assertEqual([x["content"] for x in db.history(self.client, 2)], [self.question, result.text])
        self.assertEqual(brain._picked_by_digit(self.client, "2", self.city)[0]["code"], "000001")

    def test_latest_preference_and_persistent_exclusion(self):
        self.cc.by_code["000001"]["title"] = "Нежные красные розы"
        self.assertIn("№3", self.advice("Только не красные", "Хочу нежные"))

    def test_follow_up_after_brightness_objection(self):
        db.add_message(self.client, "user", "Не белые, до 2300")
        db.add_message(self.client, "assistant", "Какой вариант вам понравился?")
        brain.respond(self.client, "Слишком яркий")
        answer = brain.respond(self.client, self.question)
        self.assertIn("№4", answer.text)
        self.assertFalse(answer.order or db.get_setting("chosen:" + self.client))
        self.assertNotIn("₽", self.advice("Тогда до 2000"))

    def test_dont_repeat_price_rejected_recommendation(self):
        first = brain.respond(self.client, self.question)
        self.assertIn("№2", first.text)
        brain.respond(self.client, "Слишком дорого")
        reply = brain.respond(self.client, self.question)
        self.assertNotIn("₽", reply.text)
        self.assertFalse(reply.order or db.get_setting("chosen:" + self.client))

    def test_unclear_price_target_needs_a_limit(self):
        self.assertNotIn("₽", self.advice("Дороговато"))
        self.assertIn("№2", self.advice("до 1500"))

    def test_lower_price_must_be_real_and_below_previous_advice(self):
        self.cc.by_code["000001"]["stock"] = 0
        self.assertIn("№3", brain.respond(self.client, self.question).text)
        self.cc.by_code["000001"]["stock"] = 1
        brain.respond(self.client, "Дороговато")
        self.assertIn("№2", brain.respond(self.client, self.question).text)
        self.assertFalse(db.get_setting("chosen:" + self.client))

    def test_budget_and_flower(self):
        self.assertIn("№4", self.advice("До 3000, тюльпаны"))
        self.set("net_limit", "2800")
        self.assertNotIn("₽", self.advice("Лучше до 2000"))

    def test_denied_ingredients_or_shades(self):
        self.assertIn("№3", self.advice("Без роз, пожалуйста"))
        self.assertIn("№4", self.advice("Только не белые"))
        self.assertNotIn("₽", self.advice("Без тюльпанов"))

    def test_no_piece_price_as_a_bouquet(self):
        self.cc.sections = [(catalog.PIECE_SECTION, list(self.cc.by_code.values()))]
        self.assertIsNone(self.advice("Хочу розы"))

    def test_no_invented_price_or_stock(self):
        self.cc.by_code["000002"]["stock"] = 0
        self.cc.by_code["000001"]["price"] = 0
        self.set("net_limit", "2000")
        self.assertNotIn("₽", self.advice())

    def test_missing_or_changed_album_and_saved_choice(self):
        for key in ("chosen", "cardstep", "active_order", "photo_retry", "editorder"):
            self.set(key, "1")
            self.assertIsNone(self.advice())
            db.del_setting(f"{key}:{self.client}")
        self.set("album_all", "000002,000001")
        self.assertIsNone(self.advice())

    def test_only_direct_questions(self):
        self.assertIn("№2", suggest(self.client, self.city, "А какой из них вы бы выбрали?"))
        for text in ("Беру 2", "Ты бы какой выбрала? Возьму 2", "Какую открытку посоветуете?"):
            self.assertIsNone(suggest(self.client, self.city, text))
        self.assertIsNone(suggest(self.client, "Минеральные Воды", self.question))
        db.set_pending_order(self.client, {"товары": [{}]})
        self.assertIsNone(self.advice())

    def test_shop_menu_number_is_not_a_bouquet_number(self):
        db.add_message(self.client, "user", "Самовывоз завтра")
        db.add_message(self.client, "assistant", brain.PICKUP_Q_HEAD)
        self.set("lastq", brain.PICKUP_Q_HEAD)
        result = brain.respond(self.client, self.question)
        self.assertIn("магазин", result.text)
        self.assertNotIn("фото №", result.text)
        self.assertFalse(brain._picked_by_digit(self.client, "2", self.city))
        with patch.object(brain.llm, "complete", return_value="Какой букет вам нравится?"):
            brain.respond(self.client, "2")
        self.assertFalse(db.get_setting("chosen:" + self.client))
        self.assertIn("Украинская", db.get_setting("pickup_shop:" + self.client) or "")

    def test_reply_to_current_pickup_menu_after_album(self):
        db.add_message(self.client, "user", "Самовывоз завтра")
        menu = brain.PICKUP_Q_HEAD + "\n1 — Орджоникидзе, 2\n2 — Украинская, 47"
        db.add_message(self.client, "assistant", menu)
        self.set("lastq", menu)
        with patch.object(brain.llm, "complete", return_value="Какой букет вам нравится?"):
            brain.respond(self.client, "1", quote=menu)
        self.assertIn("Орджоникидзе", db.get_setting("pickup_shop:" + self.client) or "")
        self.assertFalse(db.get_setting("chosen:" + self.client))
