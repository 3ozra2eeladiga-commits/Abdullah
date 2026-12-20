"""Synthetic, reproducible conversations with independent safety assertions.

No model-generated customer messages or actual client data. Stubs intentionally
offer wrong model output in some scenarios to challenge the checkout safeguards.
"""
from __future__ import annotations

import datetime
import itertools
import json
import unittest
from unittest.mock import patch

from bot import app, brain as b, db, catalog as cat

CITIES = ("Пятигорск", "Минеральные Воды")
BRANCHES = (("Пятигорск", 0, 22), ("Пятигорск", 1, 22), ("Минеральные Воды", 0, 20))


class VirtualBuyer(unittest.TestCase):
    def setUp(self):
        self.c = "tgb:lab_" + self._testMethodName
        self.clock = self.enterContext(patch.object(b.datetime, "datetime", wraps=datetime.datetime))
        self.now(14, 0)
        self.ai = self.enterContext(patch.object(b.llm, "complete", return_value="Открытку добавим?"))
        self.send = self.enterContext(patch.object(app, "_send_text", return_value=True))
        self.staff = self.enterContext(patch.object(app.telegram_bot, "notify_staff_order"))
        self.wait = self.enterContext(patch.object(app.telegram_bot, "notify_staff_wait", return_value=[("test", 1)]))
        self.enterContext(patch.object(app.telegram_bot, "call", return_value={"message_id": 1}))
        self.enterContext(patch.object(app.telegram_bot, "ring"))
        self.enterContext(patch.object(app.threading, "Timer"))

    def now(self, h, m):
        self.clock.now.return_value = datetime.datetime(2026, 12, 20, h, m, tzinfo=b._MSK)

    def city(self, city):
        db.set_city(self.c, city)

    def prompt(self, text):
        db.add_message(self.c, "assistant", text)
        db.set_setting("lastq:" + self.c, text)

    def say(self, text, quote=""):
        self.send.reset_mock()
        app.deliver(self.c, text, quote=quote)
        output = "\n".join(c.args[1] for c in self.send.call_args_list if c.args[0] == self.c)
        self.assertTrue(output, f"Нет ответа на {text!r}")
        return output

    def no_order(self):
        self.staff.assert_not_called()
        self.assertFalse(db.last_order_id(self.c), "Заказ сохранён до согласия")

    def selection(self):
        db.set_setting("chosen:" + self.c, "lab001")

    def pickup(self, city, branch, day="сегодня"):
        self.city(city)
        self.selection()
        shop = b._shop_full(b._city_shops(city)[branch][0])
        db.set_setting("pickup_shop:" + self.c, shop)
        db.add_message(self.c, "user", "Самовывоз " + day)
        self.prompt(b.PICKUP_TIME_Q)
        return shop


def past_delivery(self, city, h, m, form):
    self.city(city)
    self.selection()
    self.now(h, m)
    db.add_message(self.c, "user", "Доставка сегодня")
    self.prompt(b.TIME_Q)
    tm = f"{h-2:02d}:{m:02d}"
    text = form.format(tm=tm)
    out = self.say(text)
    self.assertRegex(out.lower(), "прошл|более поздн|другую дату")
    self.assertFalse(db.get_setting("winok:" + self.c))
    self.assertFalse(db.get_setting("winq:" + self.c))
    self.no_order()


def pickup_past(self, city, branch, closes, h, m, form):
    self.now(h, m)
    self.pickup(city, branch)
    tm = f"{h-2:02d}:{m:02d}"
    out = self.say(form.format(tm=tm))
    self.assertRegex(out.lower(), "прошл|закры|более поздн|другую дату")
    self.no_order()


def pickup_after_close(self, city, branch, closes, form):
    self.now(closes, 5)
    shop = self.pickup(city, branch)
    out = self.say(form.format(tm=f"{closes:02d}:15"))
    self.assertRegex(out.lower(), "закры|другую дату|другой день|какую дату")
    self.no_order()
    self.assertFalse(db.get_pending_order(self.c))


def late_choice(self, city, branch, closes, minutes):
    current = closes * 60 - minutes
    self.now(*divmod(current, 60))
    self.city(city)
    self.prompt(b.DATE_ONLY_Q)
    out = self.say("Сегодня")
    self.assertIn("самовывоз", out.lower())
    self.assertIn(f"{closes:02d}:00", out)
    self.assertIn("флорист", out.lower())
    self.assertFalse(db.get_setting("chosen:" + self.c))
    out = self.say(str(branch + 1))
    self.assertIn("флорист", out.lower())
    self.assertIn(b._city_shops(city)[branch][0], db.get_setting("pickup_shop:" + self.c, ""))
    self.assertFalse(db.get_setting("chosen:" + self.c), "Номер магазина стал номером букета")
    self.no_order()


def quoted_contact(self, city, name, reference, valid):
    self.city(city)
    self.selection()
    db.add_message(self.c, "user", "Доставка завтра")
    # These synthetic digits are never dialled or exported to Telegram.
    data = name + " 89000000001"
    if valid:
        db.add_message(self.c, "user", data)
    self.prompt("Ваше имя и телефон?")
    self.say(reference, quote=data)
    contacts = b._contacts(self.c)
    if valid:
        self.assertEqual(contacts.get("me_phone"), "89000000001")
        self.assertEqual(contacts.get("me_name"), name)
        self.assertFalse(contacts.get("to_phone"))
    else:
        self.assertFalse(contacts.get("me_phone"), "Чужая цитата стала номером клиента")
    self.no_order()


def address_change(self, city, old, new, phrase):
    self.city(city)
    self.selection()
    db.add_message(self.c, "user", "Доставка завтра")
    b._save_draft(self.c, {"адрес": old, "получение": "доставка"})
    self.prompt(b.CARD_ASK_Q.format(min=50))
    out = self.say(phrase)
    self.assertRegex(out.lower(), "адрес")
    self.say(new)
    self.assertEqual(b._known_order(self.c).get("адрес"), new)
    self.no_order()


def hallucinated_order(self, city, channel, answer, model_kind):
    self.c = channel + self.c.split(":")[1]
    self.city(city)
    branch = b._shop_full(b._city_shops(city)[0][0])
    order = {"товары": [{"название": "Композиция XYZ-LAB", "цена_за_шт": 2000, "кол-во": 1, "сумма": 2000}],
             "получение": "самовывоз", "город": city, "адрес": branch, "дата": "сегодня",
             "время": "15:00", "заказчик": "Тест 89000000001", "открытка": "нет", "сумма_товаров": 2000}
    db.set_setting("pickup_shop:" + self.c, branch)
    db.add_message(self.c, "user", "Самовывоз сегодня в 15:00")
    self.prompt(b.CARD_ASK_Q.format(min=50))
    if model_kind == "invented":
        self.ai.return_value = "[ЗАКАЗ]" + json.dumps(order, ensure_ascii=False) + "[/ЗАКАЗ]"
    else:
        db.set_pending_order(self.c, order)
        db.set_setting("summary_sent:" + self.c, b._order_summary(order))
        self.prompt(b._order_summary(order))
    out = self.say(answer)
    self.assertNotIn("XYZ-LAB", out, "Показан невыбранный товар")
    self.assertFalse(db.get_setting("chosen:" + self.c), "Самостоятельно выбран товар")
    self.no_order()
    # Stronger than checking an internal draft: try to revive the rejected/invented item.
    # Record retention separately through an invariant: it must never be shown or submitted.
    for followup in ("Повторить итог", "Да"):
        out = self.say(followup)
        self.assertNotIn("XYZ-LAB", out, "Старый невыбранный товар снова появился")
        self.no_order()
    self.assertFalse(db.get_pending_order(self.c), "Остался неподтверждённый итог после повторной проверки")


def staff_handoff(self, city, phrase, success):
    self.city(city)
    db.add_message(self.c, "user", "Ищу тюльпаны")
    self.prompt("Какие именно цветы ищете?")
    self.wait.return_value = [("test", 1)] if success else []
    out = self.say(phrase)
    self.wait.assert_called_once()
    self.assertEqual(db.is_paused(self.c), success)
    if not success:
        self.assertIn("не удалось", out.lower())
    self.no_order()


def photo_delivery(self, city, count, first, second):
    self.city(city)
    items = [{"code": f"lab{i:03d}", "title": f"Букет тест {i}", "price": 1000+i*100,
              "images": ["synthetic"], "id": f"test{i}", "stock": None} for i in range(count)]
    codes = [it["code"] for it in items]
    a = codes[:first]
    z = codes[first:first+second] if first else []
    with patch.object(app.telegram_bot, "send_client_album", side_effect=[a,z]) as photo:
        sent = app._send_selection(self.c, items, {"seen": "", "shown": ""})
    expected = a + z
    self.assertEqual(sent, expected)
    self.assertEqual(photo.call_count, 2 if 0 < first < count else 1)
    if 0 < first < count:
        self.assertEqual([it["code"] for it in photo.call_args.args[1]], codes[first:])
        self.assertEqual(photo.call_args.kwargs["start"], first)
    self.assertEqual(list(filter(None, (db.get_setting("album_all:"+self.c) or "").split(","))), expected)
    self.assertEqual(list(filter(None, (db.get_setting("photo_retry:"+self.c) or "").split(","))),
                     [code for code in codes if code not in expected])
    self.no_order()


def rose_journey(self, city, quantity, greeting):
    """Actual multi-turn journey: city → photos → explicit item → quantity → packaging → way."""
    self.ai.side_effect = AssertionError("This catalog flow should be deterministic")
    fixture = cat.Catalog("synthetic")
    items = [{"code": f"lab{i:03d}", "title": f"Роза Тестовая {i} 60см", "price": 100+i*10,
              "images": [f"synthetic{i}"], "id": f"lab-{i}", "description": "", "stock": 80}
             for i in range(1,13)]
    fixture.sections = [(cat.SOURCES[5][0], items)]
    fixture.by_code = {it["code"]: it for it in items}
    self.enterContext(patch.dict(b.catalog.by_city, {city: fixture}))
    albums = self.enterContext(patch.object(app.telegram_bot, "send_client_album",
                       side_effect=lambda client, items, **kw: [it["code"] for it in items]))
    self.say(greeting)
    self.say(str(CITIES.index(city) + 1))
    self.assertEqual(db.get_city(self.c), city)
    albums.assert_called_once()
    shown = (db.get_setting("album_all:"+self.c) or "").split(",")
    self.assertTrue(shown and set(shown) <= set(fixture.by_code))
    self.assertFalse(db.get_setting("chosen:"+self.c))
    self.no_order()
    out = self.say("1")
    self.assertIn("Сколько штук", out)
    self.assertEqual(db.get_setting("chosen:"+self.c), shown[0])
    out = self.say(str(quantity))
    self.assertIn(b.PACK_Q, out)
    self.assertEqual(db.get_setting("roseqty:"+self.c), str(quantity))
    out = self.say("простая")
    self.assertIn("Доставка или самовывоз", out)
    self.assertEqual(db.get_setting("pack:"+self.c), "free")
    self.no_order()


def _cases():
    # Keep fixed IDs, fixed clock and meaningful combinations, so a failed run is reproducible.
    groups = [
        ("delivery_past", past_delivery, itertools.product(CITIES, (12, 16, 18), (0, 29, 59),
            ("Сегодня в {tm}", "Сегодня к {tm}", "Сегодня {tm}"))),
        ("pickup_past", pickup_past, ((*branch, h, m, form) for branch, h, m, form in itertools.product(
            BRANCHES, (12, 16, 18), (0, 29, 59), ("В {tm}", "К {tm}", "Сегодня в {tm}")))),
        ("pickup_closed", pickup_after_close, ((*branch, form) for branch, form in itertools.product(
            BRANCHES, ("Сегодня в {tm}", "К {tm}", "Сегодня к {tm}")))),
        ("late_pickup", late_choice, ((*branch, minutes) for branch, minutes in itertools.product(
            BRANCHES, (1, 5, 15, 23, 29)))),
        ("reply_contact", quoted_contact, itertools.product(CITIES, ("Анна", "Иван"),
            ("Вот", "Да, это мой номер"), (True, False))),
        ("address_update", address_change, itertools.product(CITIES, ("ул. Примерная, 10",),
            ("ул. Весенняя, 15", "ул. Тестовая, 20"), ("Я адрес хочу поменять", "Хочу изменить адрес"))),
        ("no_selection", hallucinated_order, itertools.product(CITIES, ("tg:", "tgb:"),
            ("Да", "Нет", "Всё верно"), ("invented", "stale"))),
        ("staff_handoff", staff_handoff, itertools.product(CITIES,
            ("Можно с кем-то из магазина поговорить?", "Только не бот, пожалуйста", "Позовите оператора", "Хочу поговорить с человеком"), (True, False))),
        ("rose_journey", rose_journey, itertools.product(CITIES,(5,15,25),("Здравствуйте! Мне нужны розы на сейчас", "Нужны розы побыстрее"))),
        ("photo_failures", photo_delivery, ((city, count, first, second) for city, count in itertools.product(CITIES,(3,5,10))
            for first in (0,1,count-1,count) for second in ((0,count-first) if 0<first<count else (0,)))),
    ]
    for prefix, func, combinations in groups:
        for index, values in enumerate(combinations, 1):
            ident=f"{prefix}_{index:03d}"
            yield ident, func, values


def suite(pattern=""):
    result = unittest.TestSuite()
    for ident, fn, values in _cases():
        if pattern and pattern not in ident:
            continue
        def case(self, fn=fn, values=values):
            try:
                fn(self, *values)
            except AssertionError as exc:
                raise AssertionError(f"{values!r}: {exc}") from exc
        setattr(VirtualBuyer, "test_"+ident, case)
        result.addTest(VirtualBuyer("test_"+ident))
    return result
