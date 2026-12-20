"""Time, date and consent are separate decisions, even in a short conversation."""
import random

from bot import brain as b, db
from lab.scenarios import BRANCHES


def hm(minutes):
    hour, minute = divmod(minutes, 60)
    return f"{hour:02d}:{minute:02d}"


def exercise(self, seed):
    rng = random.Random(seed)
    city, index, closes = rng.choice(BRANCHES)
    closing = closes * 60
    now = rng.randrange(15 * 60, closing - 120)
    self.now(*divmod(now, 60))
    self.city(city)
    self.selection()
    mode = seed % 4
    if mode == 0:
        # Two messages in a row correcting the pickup time near closing.
        shop = self.pickup(city, index)
        first = hm(closing - rng.randrange(32, 58))
        last = hm(closing - rng.randrange(1, 29))
        self.now(closes - 1, rng.randint(1, 29))
        line = rng.choice(("Нет, в ", "Ой, в ", "Лучше в "))
        out = self.say(f"В {first}\n{line}{last}")
        self.assertIn(last, out)
        self.assertNotIn(first, out)
        self.assertIn(hm(closing), out)
        order = b._apply_client_state({"получение": "самовывоз"}, self.c, city)
        self.assertEqual(order["время"], last)
        self.assertEqual(order["адрес"], shop)
    elif mode == 1:
        # Customer gives only a time and then a date. Never assume the next day.
        db.add_message(self.c, "user", "Доставка")
        self.prompt(b.TIME_Q)
        value = rng.randrange(9 * 60 + 1, 14 * 60)
        at = hm(value)
        out = self.say(rng.choice(("К ", "В ", "")) + at)
        self.assertIn("дату", out.lower())
        self.assertIn("прошл", out.lower())
        self.assertFalse(db.get_setting("winq:" + self.c))
        tomorrow = rng.choice((True, False))
        out = self.say("Завтра" if tomorrow else "Сегодня")
        if tomorrow:
            expected = f"с {hm(value - 30)} до {hm(value + 30)}"
            self.assertIn(expected, out)
            self.assertEqual(db.get_setting("winq:" + self.c), expected)
        else:
            self.assertIn("прошл", out.lower())
            self.assertFalse(db.get_setting("winq:" + self.c))
        self.assertFalse(db.get_setting("winok:" + self.c))
    else:
        db.add_message(self.c, "user", "Доставка завтра")
        self.prompt(b.TIME_Q)
        if mode == 2:
            # Delivery before leaving work. A too-short slot needs separate agreement.
            start = rng.randrange(9 * 60, closing - 60)
            end = start + rng.randrange(5, 59)
            expected = f"с {hm(start)} до {hm(start + 60)}"
        else:
            # Only the last full hour fits before the branch closes.
            start = closing - rng.randrange(5, 55)
            end = closing
            expected = f"с {hm(closing - 60)} до {hm(closing)}"
        out = self.say(f"С {hm(start)} до {hm(end)}")
        self.assertIn(expected, out)
        self.assertFalse(db.get_setting("winok:" + self.c))
        accept = rng.choice((True, False))
        self.say(rng.choice(("да", "1", "подойдёт")) if accept else "2")
        if accept:
            self.assertEqual(db.get_setting("winok:" + self.c), expected)
        else:
            self.assertFalse(db.get_setting("winq:" + self.c))
            self.assertFalse(db.get_setting("winok:" + self.c))
    self.no_order()
