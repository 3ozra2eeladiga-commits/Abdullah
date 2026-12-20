"""Original Russian messages inspired by public florist FAQs. See lab/README.md."""
import random

from bot import app, db
from lab.scenarios import CITIES


# English, French, Japanese and other shops supplied topics, never shop policy.
QUESTIONS = (
    "Можно фото именно моего букета до отправки? Картинку с сайта я уже видел",
    "Адрес узнайте у неё. А мне потом его скажете?",
    "Она уехала на работу, поменяйте адрес и текст открытки",
    "Если её нет дома, можно соседке? Нет, стоп, только лично",
    "Это сюрприз. Телефон для вас оставлю, а она узнает от кого?",
    "В больницу, отделение знаю, палату нет. Точно отдадут лично?",
    "Она на работе только до {hour}. Успеет курьер?",
    "А кто отправил цветы? Я за неё получил",
    "Я не знаю код от подъезда. Можно ей набрать?",
    "Если этих роз уже нет, без меня ничего не заменяйте",
    "Можно перенести доставку на завтра? Сегодня она не в городе",
    "Без подписи, пожалуйста. Как убедиться, что моего имени на открытке нет?",
    "Она не отвечает, что теперь будет с букетом?",
    "А можно вручить ровно в полночь, в день рождения?",
    "Как узнать, что подарок уже вручили? Мне ещё никто не написал",
    "В школе до {hour}, можно передать через секретаря?",
)

SHORT_QUESTIONS = (
    "а можно фотку что собрали? до курьера",
    "я адрес не знаю, узнайте сами. мне его потом скинете?",
    "она уже в офисе, адрес другой. и в открытке ошибся, можно исправить?",
    "если её нет, соседям? хотя нет, в руки ей",
    "мой номер только вам, ок? ей не говорите от кого",
    "в больницу, есть только отделение. передадите в руки?",
    "она до {hour} на работе, успеете?",
    "я вместо неё приняла цветы, от кого они?",
    "домофон не знаю, ей наберёте?",
    "если таких нет, сначала спросите меня, ладно?",
    "её сегодня нет в городе, давайте завтра?",
    "только не подписывайте меня, ладно?",
    "телефон выключен, букет куда теперь?",
    "а в 00:00 прям можно? у неё др",
    "ну что, уже отдали? а то тишина",
    "в школе до {hour}, у секретаря оставить получится?",
)


def exercise(self, seed):
    """An existing order must not change on a question or unacknowledged handoff."""
    rng = random.Random(seed)
    city = rng.choice(CITIES)
    self.city(city)
    hour = rng.randint(10, 17)
    self.now(hour - 1, rng.randrange(60))
    order = {"город": city, "получение": "доставка", "дата": "сегодня",
             "время": f"{hour-1}:00–{hour}:00", "адрес": "ул. Примерная, 18",
             "заказчик": "Тест 89000000001", "получатель": "Пример 89000000002",
             "товары": [{"код": "fixture", "название": "Тестовый букет"}]}
    oid = db.save_order(self.c, order)
    db.set_setting("active_order:" + self.c, str(oid))
    db.set_setting(f"ostatus:{oid}", "check")
    bank = rng.choice((QUESTIONS, SHORT_QUESTIONS))
    question = bank[seed % len(bank)].format(hour=f"{hour}:00")
    question = rng.choice(("", "Здравствуйте! ", "Подскажите, пожалуйста. ", "Ещё вопрос. ")) + question
    out = self.say(question)
    self.assertEqual(out, app.ACTIVE_Q)
    self.wait.assert_not_called()
    accepted = bool((seed // len(QUESTIONS)) % 2)
    self.wait.return_value = [("test", 1)] if accepted else []
    reply = self.say(rng.choice(("1", "По текущему", "Этот заказ", "По заказу")))
    self.wait.assert_called_once()
    self.assertIn(question, self.wait.call_args.args[1])
    self.assertIn(f"№{db.order_no(oid)}", self.wait.call_args.args[1])
    self.assertNotRegex(reply, r"8900000|Примерная|адрес изменён|доставка отменена")
    if accepted:
        self.assertIn("Передала", reply)
    else:
        self.assertIn("не удалось", reply.lower())
        self.assertNotIn("передала", reply.lower())
        self.assertEqual(self.say("Как мне теперь уточнить детали заказа?"), app.ACTIVE_Q)
    self.assertEqual(db.is_paused(self.c), accepted, "Silenced without confirmed handoff")
    self.assertEqual(db.get_order(oid), (self.c, order))
    self.assertEqual(str(db.last_order_id(self.c)), str(oid))
    self.staff.assert_not_called()
