"""Reproducible, synthetic checkout conversations. Never submit the order."""
import random

from bot import brain as b, db


def exercise(self, seed: int):
    rng = random.Random(seed)
    city = rng.choice(("Пятигорск", "Минеральные Воды"))
    self.city(city)
    self.selection()
    db.add_message(self.c, "user", rng.choice(("Доставка завтра", "Доставка послезавтра")))
    sender, recipient = rng.sample(("Анна", "Елена", "Вера", "Иван", "Мария", "Павел"), 2)
    mine, theirs = (f"8900000{n:04d}" for n in rng.sample(range(1, 1000), 2))
    reply_contact = rng.randrange(2)
    if reply_contact:
        # A reply points to one of several past messages, not the most recent text.
        contact = f"{sender}{rng.choice((', ', ' '))}{mine}"
        db.add_message(self.c, "user", contact)
        db.add_message(self.c, "user", "Только без подписи")
        self.prompt("Ваше имя и телефон?")
        self.say(rng.choice(("Вот", "Вот оно!", "Вот моё имя", "Да, это мой номер")), quote=contact)
        self.assertFalse(b._contacts(self.c).get("to_phone"))
    else:
        # Without role labels Dana must ask which person will receive the bouquet.
        pair = [f"{sender} {mine}", f"{recipient} {theirs}"]
        index = rng.randrange(2)
        if index == 0:
            pair.reverse()
        self.prompt("Ваше имя и телефон, и имя и телефон получателя?")
        out = self.say(rng.choice((", ", "\n", ". ")).join(pair))
        self.assertIn("Кто получит", out)
        self.no_order()
        self.say(rng.choice((("1", "Первый"), ("2", "Второй"))[index]))
        self.assertEqual(b._contacts(self.c).get("to_phone"), theirs)
        self.assertEqual(b._contacts(self.c).get("to_name"), recipient)
    self.assertEqual(b._contacts(self.c).get("me_name"), sender)
    self.assertEqual(b._contacts(self.c).get("me_phone"), mine)
    self.no_order()

    # Combine anonymity with an address change during a different checkout step.
    old = f"ул. Примерная, {rng.randint(1, 99)}"
    new = f"ул. Тестовая, {rng.randint(1, 99)}, кв. {rng.randint(1, 60)}"
    b._save_draft(self.c, {**b._draft(self.c), "получение": "доставка", "адрес": old})
    db.add_message(self.c, "user", old)
    self.prompt(b.CARD_ASK_Q.format(min=50))
    private = rng.choice(("Анонимно", "Пусть будет секрет", "Не называйте моё имя", "Не говорите от кого"))
    delegate = rng.choice(("Адрес сами узнаете?", "Уточните адрес у получателя",
                           "Она уехала, позвоните ей сами", "Адреса не знаю, узнайте у неё"))
    requests = [private, delegate]
    rng.shuffle(requests)
    for message in requests:
        out = self.say(message)
        self.assertNotIn(old, out)
        self.no_order()

    order = {"получение": "доставка", "адрес": old}
    b._apply_client_state(order, self.c, city)
    self.assertEqual(order["адрес"], "узнать у получателя")
    self.assertIn("Не раскрывать отправителя", order["комментарий"])
    self.assertIn("узнать у получателя", order["комментарий"])
    if rng.randrange(2):
        # The customer learns the new address. The delegated call is no longer needed.
        quote = rng.choice((True, False))
        if quote:
            db.add_message(self.c, "user", new)
        self.say(rng.choice(("Я адрес хочу поменять", "Изменить адрес", "Хочу поменять адрес")))
        if quote:
            self.say(rng.choice(("Сюда", "Вот сюда")), quote=new)
        else:
            self.say(new)
        order = b._known_order(self.c)
        b._apply_client_state(order, self.c, city)
        self.assertEqual(order["адрес"], new)
        self.assertNotIn("узнать у получателя", order["комментарий"])
        self.assertIn("Не раскрывать отправителя", order["комментарий"])
    self.assertIn(mine, order["заказчик"])
    self.assertNotIn(mine, order.get("получатель", ""))
    if not reply_contact:
        self.assertIn(theirs, order["получатель"])
        self.assertIn(recipient, order["получатель"])
    self.assertEqual(db.get_city(self.c), city)
    self.no_order()
