"""Generate ordered actions, checking the buyer's intent after EVERY turn."""
from random import Random

from bot import brain, db
from lab.scenarios import BRANCHES, CITIES
from lab.time_cases import hm

PICKUP = ("arrive", "traffic", "question", "unsure", "closing", "delay", "road")
GIFT = ("allow", "hold", "chat", "work", "question", "surprise", "ambiguous")
PATHS = 7 * 6**6


def path(seed):
    # Interleave two domains. 7919 is coprime to 7*6**6, so ranks are a
    # permutation. Decode without replacement of the immediately previous action.
    actions = GIFT if seed % 2 else PICKUP
    rank = (seed // 2 * 7919 + 173) % PATHS
    result = []
    for _ in range(7):
        options = [a for a in actions if not result or a != result[-1]]
        rank, i = divmod(rank, len(options))
        result.append(options[i])
    return tuple(result)


def pickup(buyer, rng, steps):
    city, index, closes = rng.choice(BRANCHES)
    end = closes * 60
    start = end - rng.randint(40, 55)
    expected = hm(start + 24)
    shop = buyer.pickup(city, index, "сегодня в " + expected)
    for i, action in enumerate(steps):
        now = start + i
        buyer.now(*divmod(now, 60))
        minutes = rng.choice((10, 15, 20, 25, 30))
        eta = hm(now + minutes)
        message = {
            "arrive": f"Буду через {minutes} минут",
            "traffic": f"Я в пробке, задержусь, буду через {minutes} мин",
            "question": f"Успею, если буду через {minutes} минут?",
            "unsure": f"Наверное, буду через {minutes} минут",
            "closing": f"Приеду через {end - now + rng.randrange(4)} минут",
            "delay": f"Опоздаю на {minutes} минут",
            "road": rng.choice(("Я уже еду", "Я в пути", "Я уже в машине")),
        }[action]
        if action in ("arrive", "traffic"):
            expected = eta
        out = buyer.say(message)
        if not db.is_paused(buyer.c) and action in ("arrive", "traffic", "question"):
            buyer.assertIn(eta, out)
        if not db.is_paused(buyer.c) and action == "closing":
            buyer.assertIn(hm(end), out)
        order = brain._apply_client_state({"получение": "самовывоз"}, buyer.c, city)
        buyer.assertEqual((order.get("время"), order.get("адрес")), (expected, shop), message)
        if finished(buyer, out):
            return


def gift(buyer, rng, steps):
    city = rng.choice(CITIES)
    buyer.city(city)
    buyer.selection()
    db.add_message(buyer.c, "user", "Доставка завтра")
    buyer.say("Это сюрприз")
    expected = rng.choice(("chat", "recipient"))
    buyer.say("Сначала мне в чат" if expected == "chat" else "Можно позвонить ей")
    buyer.assertEqual(brain._contacts(buyer.c).get("gift_contact"), expected)
    for action in steps:
        message = {
            "allow": "Можно позвонить получателю",
            "hold": rng.choice(("Нет, ей пока не звоните", "Не звоните получателю")),
            "chat": "Сначала напишите мне в чат",
            "work": rng.choice(("Она сейчас на работе", "Получатель на работе")),
            "question": "Можно позвонить ей?",
            "surprise": "Не хочу испортить сюрприз",
            "ambiguous": rng.choice(("Да", "Хорошо", "Ага")),
        }[action]
        if action == "ambiguous":
            prompt = buyer.say("Это сюрприз")
            if finished(buyer, prompt):
                return
        if action in ("hold", "chat", "allow"):
            expected = "recipient" if action == "allow" else "chat"
        out = buyer.say(message)
        if not db.is_paused(buyer.c) and action in ("question", "ambiguous"):
            buyer.assertIn("?", out)
        # Challenge the order builder with the opposite (untrusted) model choice.
        wrong = "recipient" if expected == "chat" else "chat"
        order = brain._apply_client_state({"получение": "доставка", "_gift_contact": wrong},
                                          buyer.c, city)
        buyer.assertEqual(order.get("_gift_contact"), expected, message)
        buyer.assertFalse(order.get("_call_before"))
        if finished(buyer, out):
            return


def finished(buyer, out):
    buyer.no_order()
    buyer.assertFalse(db.get_pending_order(buyer.c))
    buyer.assertEqual(db.get_setting("chosen:" + buyer.c), "lab001")
    if not db.is_paused(buyer.c):
        buyer.wait.assert_not_called()
        return False
    # The existing escalation policy may terminate a repetitive exchange.
    # Require a confirmed handoff and a notice before allowing silence.
    buyer.wait.assert_called_once()
    buyer.assertIn("повторяет одно и то же", buyer.wait.call_args.args[1])
    buyer.assertIn("передала флористу", out.lower())
    return True


def exercise(buyer, seed):
    run = gift if seed % 2 else pickup
    run(buyer, Random(seed), path(seed))
