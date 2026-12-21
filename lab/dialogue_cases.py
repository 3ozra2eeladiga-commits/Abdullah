"""Reproducible interruptions during checkout and feedback after handoff."""
import json
from random import Random
from unittest.mock import patch

from bot import app, brain, db
from lab.bouquet_cases import rose_catalog
from lab.scenarios import CITIES

HELLO = ("Привет!", "Здравствуйте!", "Добрый день!", "Салам!", "Доброе утро!", "Извините,", "Алло,", "")
ASK = (
    "По цене подвинетесь", "Торг уместен", "Скинь немного", "Оплата картой",
    "А уступите", "Скидочку сделаете", "Скажите пожалуйста скидку сделаете",
    "Скидка за объем", "Можно скидку", "Скидки есть", "Скинете немного",
    "Можно скидочку", "Сделайте скидку пожалуйста", "Уступите чуть-чуть",
    "А скидочка", "По цене подвинетесь?",
)
REQUEST = (
    "Пришлите фото до выезда, пожалуйста", "Она не берёт трубку, что делать?",
    "Прошу сначала написать мне, это сюрприз", "Не называйте отправителя, ладно?",
    "Как узнать, где курьер?", "Домофон не работает, пусть наберёт",
    "Можно поменять текст открытки?", "Если опоздаете, она уйдёт, успеваем?",
    "В больнице пропускной режим, передадите на посту?", "Не оставляйте у соседей",
    "Скажите, а замены со мной согласуют?", "Получатель в другом корпусе, как быть?",
    "Уже вручили? Мне пока ничего не написали", "Не указывайте цену на букете",
    "А если она на совещании до обеда?", "Она уехала, можно перенести на завтра?",
)
GOOD = ("Спасибо, мама в восторге!", "Спасибо, успели ❤️", "Всё супер!", "Очень красиво, спасибо!",
        "Прекрасный букет!", "Спасибо, сюрприз удался", "Всё понравилось", "Класс, очень рады!")
BAD = ("цветы сломаны", "букет совсем не как на фото", "курьер опоздал",
       "цветы завяли", "не привезли открытку", "розы несвежие", "букет не тот", "доставка опоздала")


CONTEXT = (
    "Я в другом городе.", "Пишу с работы, не могу говорить.", "Это подарок маме.",
    "У нас годовщина.", "Девушка сейчас на смене.", "Там закрытая территория.",
    "Я перепутал время.", "Интернет пропадает.", "Она на занятиях.",
    "Встреча затянулась.", "У неё сегодня день рождения.", "Получатель в дороге.",
    "Заказываю из-за границы.", "В подъезде нет связи.", "Это подарок от коллектива.",
    "Только увидел ваше сообщение.",
)


def delivery_path(index):
    # Traverse the product without repeats, with all request types in every batch.
    rank = index * 7919
    parts = []
    for choices in (REQUEST, CONTEXT, HELLO, (0, 1, 2, 3), range(8), (False, True)):
        rank, pos = divmod(rank, len(choices))
        parts.append(choices[pos])
    return tuple(parts)


def exercise(self, seed):
    rng = Random(seed)
    index = seed // 2
    city = rng.choice(CITIES)
    self.now(16, 59)
    if seed % 2:
        after_sale(self, rng, city, index)
    else:
        checkout(self, rng, city, index)


def checkout(self, rng, city, index):
    rose_catalog(self, rng, city, 120, rng.randrange(90, 151))
    album = app.telegram_bot.send_client_album
    greeting = rng.choice(HELLO)
    opening = rng.choice(("Мне нужны розы на завтра", "Покажите розы", "Нужны розы побыстрее"))
    self.assertIn("город", self.say((greeting + " " + opening).strip()).lower())
    self.now(17, rng.choice((1, 2, 9)))
    city_reply = self.say(str(CITIES.index(city) + 1))
    if opening == "Покажите розы":
        self.assertIn(brain.DATE_ONLY_Q, city_reply)
        album.assert_not_called()
        self.say("На завтра")
    album.assert_called_once()
    shown = db.get_setting("album_all:" + self.c).split(",")
    number = rng.randint(1, len(shown))
    qty = rng.choice((51, 75, 101))
    if rng.getrandbits(1):
        self.say(f"Фото {number}")
        reply = self.say(f"{qty} шт")
    else:
        reply = self.say(f"{number}, {qty} шт")
    self.assertEqual(db.get_setting("chosen:" + self.c), shown[number - 1])
    self.assertEqual(db.get_setting("roseqty:" + self.c), str(qty))
    self.assertIn(brain.PACK_Q, reply)
    reply = self.say(rng.choice(("простая", "на ваше усмотрение", "на ваш вкус")))
    self.assertIn(brain.WAY_Q, reply)
    self.ai.return_value = "Ваше имя и телефон?"
    next_step = self.say(rng.choice(("1", "Доставка")))
    if "дат" in next_step.lower() or "врем" in next_step.lower():
        next_step = self.say("Завтра с 14 до 16")
    self.assertRegex(next_step.lower(), "имя|зовут|телефон")
    name = rng.choice(("Анна", "Иван", "Олег", "Мария"))
    self.assertIn("телефон", self.say(name).lower())
    self.ai.return_value = "Какой букет вы выбрали?"
    question = ASK[index % len(ASK)]
    reply = self.say(question)
    self.assertEqual(brain._contacts(self.c).get("me_name"), name, question)
    self.assertIn("телефон", reply.lower())
    self.assertNotIn("Какой букет", reply)
    self.assertIn("ссылку" if "картой" in question else "флорист", reply.lower())
    if rng.getrandbits(1):
        followup = "Скидка за объем?" if "картой" in question else "Можно оплатить картой?"
        answer = self.say(followup)
        self.assertIn("ссылку" if "картой" in followup else "флорист", answer.lower())
        self.assertEqual(brain._contacts(self.c).get("me_name"), name)
    self.assertEqual(db.get_setting("chosen:" + self.c), shown[number - 1])
    self.say("80000000001")
    self.assertEqual(brain._contacts(self.c).get("me_phone"), "80000000001")
    self.no_order()


def after_sale(self, rng, city, index):
    self.city(city)
    order = {"город": city, "получение": "доставка", "дата": "сегодня",
             "товары": [{"код": "fixture", "название": "Тестовый букет"}]}
    oid = db.save_order(self.c, order)
    db.set_setting("active_order:" + self.c, str(oid))
    db.set_setting(f"ostatus:{oid}", "check")
    question, context, greeting, kind, ending, retry = delivery_path(index)
    request = f"{greeting} {context} {question}".strip()
    if retry:
        self.wait.return_value = []
        self.assertEqual(self.say(question), app.ACTIVE_Q)
        self.assertIn("не удалось", self.say("По заказу").lower())
        self.assertFalse(db.is_paused(self.c))
        self.wait.reset_mock()
        self.wait.return_value = [("test", 1)]
    self.assertEqual(self.say(request), app.ACTIVE_Q)
    self.assertIn("Передала", self.say(rng.choice(("1", "Этот заказ", "По текущему"))))
    self.wait.assert_called_once()
    self.assertIn(request, self.wait.call_args.args[1])
    db.resume(self.c)
    self.wait.reset_mock()
    app.on_delivered(oid, None)
    self.assertIn(app.REVIEW_Q, self.send.call_args.args[1])
    with patch.object(app.telegram_bot, "notify_staff") as thanks:
        if kind == 0:
            answer = self.say(GOOD[ending])
            self.assertIn("Спасибо", answer)
            thanks.assert_called_once()
            self.wait.assert_not_called()
        else:
            issue = BAD[ending]
            if kind == 1:
                self.assertEqual(self.say(str(rng.randint(1, 3))), app.REVIEW_WHY)
            else:
                issue = rng.choice(("Спасибо, но ", "Красиво, но ", "Разочарована, ")) + issue
            self.assertEqual(self.say(issue), app.REVIEW_THANKS)
            self.wait.assert_called_once()
            self.assertIn(issue, self.wait.call_args.args[1])
            thanks.assert_not_called()
    review = json.loads(db.get_setting(f"rev:{oid}"))
    self.assertEqual(review["s"] >= 4, kind == 0)
    self.assertEqual(db.get_order(oid), (self.c, order))
    self.assertEqual(str(db.last_order_id(self.c)), str(oid))
