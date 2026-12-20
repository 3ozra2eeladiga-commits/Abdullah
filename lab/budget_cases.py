"""First-time buyer changes their mind after seeing the first photos."""
import random
from unittest.mock import patch

from bot import app, brain, catalog, db
from lab.scenarios import CITIES


def exercise(self, seed):
    rng = random.Random(seed)
    city = rng.choice(CITIES)
    self.city(city)
    self.now(rng.randrange(9, 18), rng.randrange(60))
    cap = rng.randrange(1800, 5500, 50)
    # Include cheaper options and items just over both limits.
    offers = [dict(code=f"ad{i:04x}", id=f"sample-{i}", title=f"Букет Тест {i}",
                   images=[f"mock-{i}"], stock=None, description="", price=cap + 25 * (i - 22))
              for i in range(1, 45)]
    rng.shuffle(offers)
    fixture = catalog.Catalog("synthetic")
    fixture.sections = [(catalog.SOURCES[1][0], offers)]
    fixture.by_code = {it["code"]: it for it in offers}
    self.enterContext(patch.dict(brain.catalog.by_city, {city: fixture}))
    albums = self.enterContext(patch.object(app.telegram_bot, "send_client_album",
                       side_effect=lambda client, batch, **kw: [it["code"] for it in batch]))
    db.add_message(self.c, "user", rng.choice(("Нужен подарок завтра", "На завтра", "Букет послезавтра")))
    self.prompt("На какую сумму подобрать цветы?")
    intro = rng.choice(("Я первый раз заказываю. ", "Ничего в цветах не понимаю. ",
                        "У мамы день рождения. ", "Подруге на выпускной. ", "Нужен сюрприз. "))
    price = rng.choice((str(cap), f"{cap:,}".replace(",", " ")))
    question = rng.choice(("Есть букет до {} рублей?", "Что есть до {} ₽?", "Покажите букеты до {}"))
    self.say(intro + question.format(price))
    albums.assert_called_once()
    initial = albums.call_args.args[1]
    self.assertTrue(initial)
    self.assertTrue(all(it["price"] <= cap for it in initial))
    self.assertFalse(db.get_setting("chosen:" + self.c))
    self.no_order()
    albums.reset_mock()
    low, high = cap - 500, cap - rng.choice((100, 150, 200))
    self.say(f"Что есть от {low} до {high}?")
    albums.assert_called_once()
    changed = albums.call_args.args[1]
    self.assertTrue(changed)
    self.assertTrue(all(low <= it["price"] <= high for it in changed))
    self.assertFalse(db.get_setting("chosen:" + self.c))
    self.assertFalse(db.get_pending_order(self.c))
    self.no_order()
