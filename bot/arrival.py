"""Pickup ETAs in the current draft. Do not promise that assembly is complete."""
import datetime
import re

from . import brain as b, db


_ROAD = r"(?:я )?(?:уже )?(?:в машине|в пути|в дороге|еду(?: к вам)?|выехал[аи]?|(?:стою )?в пробке)"
_VERB = r"(?:буду|приеду|подъеду|заеду|заберу)(?: у вас| к вам)?"
_DELAY = r"(?:я )?(?:задержусь|задерживаюсь|опаздываю|опоздаю)"
_UNSURE = re.compile(
    r"^(?:а )?(?:(?:я |вы )?успе(?:ю|ем|ете)(?: ли)?(?:,? если)?|если|"
    r"(?:я )?(?:может быть|может|наверное?|возможно|не уверена?|не знаю|вряд ли)),? "
)
_ETA = re.compile(
    rf"(?:я )?(?:{_VERB} )?"
    r"(?:через (\w{1,12}) ?мин(?:ут(?:ы|у|а)?)?|минут через (\w{1,12})|через (полчаса|час))"
    rf"(?: (?:я )?{_VERB})?"
)


def arrival_reply(client, city, text):
    """Called for pickup only. Record an absolute ETA just once, before asking what is missing."""
    phrase = " ".join(text.lower().split()).strip(" .!?")
    on_road = re.fullmatch(_ROAD, phrase)
    phrase = re.sub(rf"^{_ROAD}[,.!]? ", "", phrase)
    phrase = re.sub(rf"^{_DELAY}[,.!]? (?=(?:я )?{_VERB} )", "", phrase)
    phrase, unsure = _UNSURE.subn("", phrase)
    phrase, timing_question = re.subn(r"[,!.] (?:мы |я |вы )?успе(?:ю|ем|ете)$", "", phrase)
    hypothetical = unsure or timing_question or "?" in text
    # «Опоздаю на 15 минут» is a delay relative to another time, not an ETA from now.
    delay = re.fullmatch(rf"(?:{_DELAY}(?: на \w+(?: мин\w*)?)?|"
                         rf"(?:я )?не (?:успею|успеваю)(?:,? задержусь)?|"
                         rf"(?:я )?не (?:смогу|успею|успеваю|{_VERB}) через \w+ мин\w*|"
                         rf"(?:я )?(?:{_VERB} )?не через \w+ мин\w*|через \w+ мин\w* не (?:смогу|успею|{_VERB}))", phrase)
    match = _ETA.fullmatch(phrase)
    if not (match or on_road or delay):
        return
    if any(db.get_setting(f"{key}:{client}") for key in ("active_order", "ocheck", "editorder", "cardstep")):
        return
    shops = b._city_shops(city)
    if not shops:
        return
    now = datetime.datetime.now(b._MSK)
    eta = None
    if match:
        n = match[1] or match[2] or ""
        minutes = {"полчаса": 30, "час": 60}.get(match[3])
        if minutes is None:
            minutes = int(n) if re.fullmatch("[0-9]{1,3}", n) else b._REL_NUM.get(n)
        if not isinstance(minutes, int) or not 1 <= minutes <= 999:
            return
        eta = now + datetime.timedelta(minutes=minutes)

    users = [m["content"] for m in db.history(client, 1000) if m["role"] == "user"]
    known = b._known_order(client)
    day = b._latest_date(users) or str(known.get("дата") or "")
    # A quoted, unaccepted request must not be reinterpreted as a new pickup slot
    # every time the history is read (_no_card_text ignores quoted text).
    def clarify(question):
        db.add_message(client, "user", f"«{text}»")
        return question

    if day and b._resolve_date(day) != now.date():
        return clarify(f"Вы указали «{day}». Если планы изменились, на какой день и время перенести самовывоз?")
    saved = db.get_setting(f"pickup_shop:{client}")
    selected = b._shop_in(saved, shops) if saved else None
    if not selected and len(shops) == 1:
        selected = shops[0]
    branches = [selected] if selected else shops
    hours = [b._fulfillment_hours(city, True, address) for address, _ in branches]
    opening, closing = min(x[0] for x in hours), max(x[1] for x in hours)
    start, end = round(opening * 60), round(closing * 60)
    if now.hour * 60 + now.minute >= end:
        return clarify(f"Сегодня уже закрылись в {b._hm(closing)} 🌸 На какой день перенесём самовывоз?")
    if delay:
        return clarify(f"Сегодня работаем до {b._hm(closing)}. К какому времени получится подъехать?")
    if not selected:
        choices = b._shop_options(enumerate(shops, 1), eta.strftime("%H:%M") if eta else "")
        menu = f"{b.PICKUP_Q_HEAD}\n\n{choices}\n\nОтветьте цифрой. Готовность подтвердит флорист 🌸"
    if eta:
        minute = eta.hour * 60 + eta.minute
        if eta.date() != now.date() or minute > end:
            return clarify(f"К {eta:%H:%M} магазин уже закроется. Сегодня работаем до {b._hm(closing)}. "
                           "Когда ещё вам удобно забрать букет?")
        if minute == end:
            return clarify(f"В {eta:%H:%M} мы как раз закрываемся. Получится приехать чуть раньше?")
        if minute < start:
            return clarify(f"В {eta:%H:%M} магазин ещё закрыт. Открываемся в {b._hm(opening)}. "
                           "Сможете подъехать позже?")
        if hypothetical:
            if not selected:
                return clarify(menu)
            prompt = ("Если время меняется, напишите новое." if b._pickup_time(users) or known.get("время")
                      else "На какое время рассчитывать?")
            return clarify(f"В {eta:%H:%M} магазин будет открыт, работаем до {b._hm(closing)}. "
                           f"Готовность подтвердит флорист. {prompt}")
        pending = db.get_pending_order(client)
        if pending and pending.get("время") == f"{eta:%H:%M}":
            return clarify(f"В итоге уже указано {eta:%H:%M}. Работаем до {b._hm(closing)}. "
                           "Дождитесь подтверждения готовности от флориста 🌸")
        if pending:
            return clarify(f"Вы будете примерно в {eta:%H:%M}. Работаем до {b._hm(closing)}. "
                           f"Если нужно поменять время в итоге, напишите «сегодня в {eta:%H:%M}».")
        # An explicit ETA supersedes a vague «как можно скорее».
        db.del_setting(f"asap:{client}")
        text = f"Буду сегодня в {eta:%H:%M}"
    db.add_message(client, "user", text)
    if not selected:
        return menu
    if not saved:
        db.set_setting(f"pickup_shop:{client}", b._shop_full(selected[0]))
    info = f"{b._shop_full(selected[0])}, сегодня с {b._hm(opening)} до {b._hm(closing)}."
    if not eta:
        scheduled = b._pickup_time(users) or known.get("время")
        if not scheduled:
            return f"{info} Готовность подтвердит флорист. Когда примерно будете?"
        if db.get_pending_order(client):
            return f"{info} Дождитесь подтверждения готовности от флориста 🌸"
    if not known.get("_выбран"):
        question = b._selection_question(client)
    elif not known.get("заказчик") and not b._known_phones(users, known):
        question = b._contacts_next_q(dict(b._contacts(client), pickup=True))
    else:
        question = b._next_question(users + [text], city, known)
    intro = f"Ориентируюсь на {eta:%H:%M}. " if eta else ""
    return f"{intro}{info} Готовность подтвердит флорист 🌸\n\n{question}"
