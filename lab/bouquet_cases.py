"""Reproducible, synthetic album choices, rejected varieties and wrong draft lines."""
import random
from unittest.mock import patch

from bot import app, brain, catalog, db


def rose_catalog(self, rng, city, stock, price):
    fixture = catalog.Catalog("synthetic")
    items = [dict(code=f"abc{i:03d}", id=f"sample-{i}", title=f"Роза Тест {i} 60см",
                  price=price + 10 * i, images=[f"mock-{i}"], stock=stock, description="")
             for i in range(1, 13)]
    fixture.sections = [(catalog.SOURCES[5][0], items)]
    fixture.by_code = {it["code"]: it for it in items}
    self.enterContext(patch.dict(brain.catalog.by_city, {city: fixture}))
    self.enterContext(patch.object(brain, "random", rng))
    self.enterContext(patch.object(catalog, "random", rng))
    self.enterContext(patch.object(app.telegram_bot, "send_client_album",
                                  side_effect=lambda client, batch, **kw: [it["code"] for it in batch]))
    return fixture


def exercise(self, seed: int):
    rng = random.Random(seed)
    mode = rng.choice(("separate", "combined", "shortage", "replace"))
    city_n, city = rng.choice(((1, "Пятигорск"), (2, "Минеральные Воды")))
    qty = rng.choice((3, 5, 7, 9, 11, 15, 21, 25, 31, 51))
    stock = rng.randint(1, qty - 1) if mode == "shortage" else rng.randint(qty, 100)
    price = rng.randrange(90, 300, 5)
    fixture = rose_catalog(self, rng, city, stock, price)
    opening = rng.choice(("Нужны розы побыстрее", "Покажите розы", "Здравствуйте! Мне нужны розы на сейчас"))
    self.say(opening)
    city_reply = self.say(str(city_n))
    if opening == "Покажите розы":
        self.assertIn(brain.DATE_ONLY_Q, city_reply)
        self.assertFalse(db.get_setting("album_all:" + self.c))
        self.say("На завтра")
    self.assertEqual(db.get_city(self.c), city)
    shown = (db.get_setting("album_all:" + self.c) or "").split(",")
    self.assertTrue(shown and set(shown) <= set(fixture.by_code))
    self.assertFalse(db.get_setting("chosen:" + self.c))
    self.no_order()

    number = rng.randint(1, len(shown))
    code = shown[number - 1]
    declined = None
    if mode == "combined":
        out = self.say(rng.choice((f"{number}, {qty} шт", f"{number} - {qty}шт", f"фото {number}, {qty} шт")))
    else:
        out = self.say(rng.choice((str(number), f"Фото {number}", f"№{number}")))
        self.assertIn("Сколько штук", out)
        self.assertEqual(db.get_setting("chosen:" + self.c), code)
        if mode == "replace":
            self.no_order()
            declined = fixture.by_code[code]
            self.say(rng.choice(("Хочу другой букет", "Давайте другой", "Этот не нужен")))
            self.assertFalse(db.get_setting("chosen:" + self.c))
            self.assertFalse(db.get_pending_order(self.c))
            self.assertFalse(db.last_order_id(self.c))
            # The refusal generates a florist note, not a confirmed order.
            self.staff.assert_called_once()
            self.assertNotIn("order_id", self.staff.call_args.kwargs)
            self.staff.reset_mock()
            updated = db.get_setting("album_all:" + self.c).split(",")
            self.assertGreater(len(updated), len(shown))
            self.assertNotIn(code, updated[len(shown):])
            number = rng.randint(len(shown) + 1, len(updated))
            code = updated[number - 1]
            self.say(str(number))
            self.assertEqual(db.get_setting("chosen:" + self.c), code)
        out = self.say(rng.choice((str(qty), f"{qty} шт", f"{qty} штук")))
    self.assertEqual(db.get_setting("chosen:" + self.c), code)
    self.assertEqual(db.get_setting("roseqty:" + self.c), str(qty))
    item = fixture.by_code[code]
    self.assertIn(item["title"], out)
    if mode == "shortage":
        self.assertIn("флорист", out.lower())
        self.assertIn(f"{stock} шт", out)
        self.assertNotIn("Отлично", out)
    else:
        self.assertIn(brain.PACK_Q, out)
    # A model-proposed product and quantity cannot override the actual album choice.
    wrong = declined or rng.choice([it for it in fixture.by_code.values() if it["code"] != code])
    draft = {"товары": [{"код": wrong["code"], "название": wrong["title"], "кол-во": qty + 2}]}
    brain._apply_client_state(draft, self.c, city)
    self.assertEqual([(i["код"], i["кол-во"], i["сумма"]) for i in draft["товары"]],
                     [(code, qty, qty * item["price"])])
    self.no_order()
