"""Synthetic conversations with timed interruptions. No sleep or live traffic."""
from random import Random
from unittest.mock import patch

from bot import app, brain as b, db
from lab.bouquet_cases import rose_catalog
from lab.scenarios import CITIES


def exercise(self, seed):
    rng = Random(seed)
    city = rng.choice(CITIES)
    clock = self.enterContext(patch.object(db.time, "time"))
    minute = 0

    def pause():
        nonlocal minute
        minute += rng.choice((2, 3, 5, 9, 15))
        self.now(14 + minute // 60, minute % 60)
        clock.return_value = self.clock.now.return_value.timestamp()

    pause()
    route = seed % 4
    if route == 0:
        rose_catalog(self, rng, city, 120, rng.randint(90, 150))
        opening = rng.choice(("Покажите розы", "Нужны розы побыстрее"))
        self.say(opening)
        city_reply = self.say(str(CITIES.index(city) + 1))
        if opening == "Покажите розы":
            self.assertIn(b.DATE_ONLY_Q, city_reply)
            self.assertFalse(db.get_setting("album_all:" + self.c))
            self.say("На завтра")
        first = db.get_setting("album_all:" + self.c).split(",")
        n = rng.randint(1, len(first))
        self.say(f"Фото {n}")
        self.assertEqual(db.get_setting("chosen:" + self.c), first[n-1])
        pause()
        self.say(rng.choice(("Давайте другой", "Этот не нужен", "Хочу другой букет")))
        self.assertFalse(db.get_setting("chosen:" + self.c))
        self.staff.assert_called_once()
        self.assertNotIn("order_id", self.staff.call_args.kwargs)
        self.staff.reset_mock()
        updated = db.get_setting("album_all:" + self.c).split(",")
        self.assertNotIn(first[n-1], updated[len(first):])
        pause()
        choice = rng.randint(len(first)+1, len(updated))
        self.say(str(choice))
        qty = rng.choice((7, 11, 21, 51))
        self.assertIn(b.PACK_Q, self.say(f"{qty} шт"))
        self.assertIn(b.WAY_Q, self.say(rng.choice(("на ваш вкус", "простая", "на ваше усмотрение"))))
        self.assertEqual(db.get_setting("chosen:" + self.c), updated[choice-1])
    else:
        self.city(city)
        self.selection()
        db.add_message(self.c, "user", rng.choice(("Букет на завтра", "Цветы на послезавтра")))
        self.prompt(b.WAY_Q)
        self.ai.return_value = rng.choice(("Как вас зовут?", "Ваше имя и телефон?", "Ваш телефон?"))
        form = b._form_q([1, 2, 3, 8, 7])
        self.assertIn(form, self.say(rng.choice(("1", "Доставка", "Давайте доставку"))))
        pause()
        if route == 1:
            refusal = rng.choice(("Можно без фамилии?", "Фамилию не скажу", "Я фамилию не дам",
                                  "Не хочу указывать фамилию", "Давайте без фамилии"))
            self.assertIn(form, self.say(refusal))
            self.assertFalse(db.get_setting("ownref:" + self.c))
            pause()
            self.assertIn(b.OWN_EXPLAIN, self.say(rng.choice(("Свой номер не дам", "Телефон не дам"))))
            self.assertIn(b.OWN_SKIP_Q, self.say(rng.choice(("Нет", "Не хочу", "Неа"))))
        elif route == 2:
            sender, receiver = rng.sample(("Анна", "Иван", "Олег", "Мария"), 2)
            mine, theirs = (f"8000000{i:04d}" for i in rng.sample(range(1, 999), 2))
            old = f"ул. Мира, {rng.randint(1, 80)}"
            new = f"ул. Тестовая, {rng.randint(1, 99)}, кв. {rng.randint(1, 70)}"
            self.say(f"1. {sender}\n2. {mine}\n3. {receiver} {theirs}\n4. {old}")
            pause()
            self.say(rng.choice(("Изменить адрес", "Хочу поменять адрес", "Я адрес хочу поменять")))
            self.say(new)
            order = b._known_order(self.c)
            b._apply_client_state(order, self.c, city)
            self.assertEqual(order["адрес"], new)
            self.assertIn(mine, order["заказчик"])
            self.assertIn(theirs, order["получатель"])
        else:
            db.set_setting("await:" + self.c, "123")
            db.pause(self.c, 1)
            with patch.object(app.telegram_bot, "notify_staff", return_value=[("1", 1)]) as remind:
                confirmed = rng.getrandbits(1)
                if confirmed:
                    db.set_setting("awaitmsgs:" + self.c, '[["1", 1]]')
                check = rng.choice(("Вы точно передали мой вопрос?", "Передали вопрос флористу?",
                                    "Вы уже передали вопрос?", "Точно передали вопрос?"))
                self.assertIn("вопрос отправлен" if confirmed else "нет подтверждения", self.say(check).lower())
                remind.assert_not_called()
                pause()
                wait = rng.choice(("Есть кто-нибудь? Я всё ещё жду", "Я ещё жду ответа", "Я до сих пор жду"))
                self.assertIn("Напомнила", self.say(wait))
                self.say("Есть кто-нибудь? Я всё ещё жду")
                remind.assert_called_once()
                self.assertTrue(db.is_paused(self.c))
        self.assertEqual(db.get_setting("chosen:" + self.c), "lab001")
    self.assertEqual(db.get_city(self.c), city)
    self.no_order()
