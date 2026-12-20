"""Подсказка по уже отправленной подборке. Совет не меняет выбор клиента."""
import re

from . import catalog as catalog_mod, db


_WHICH = r"(?:какой|какую|что)(?: букет| вариант| композицию)?(?: из (?:них|этих|букетов|вариантов))?"
_WHO = r"(?:ты|вы)(?: сама| сами)?"
_REQUEST = re.compile(
    rf"(?:а )?(?:(?:{_WHO} бы {_WHICH}|{_WHO} {_WHICH} бы|{_WHICH} (?:{_WHO} )?бы|{_WHICH} бы {_WHO}) "
    rf"(?:выбрала|выбрали|взяла|взяли|посоветовала|посоветовали)|"
    rf"{_WHICH} (?:{_WHO} )?(?:посоветуете|посоветуешь|порекомендуете|порекомендуешь)|"
    rf"{_WHICH} (?:тебе|вам) (?:больше нравится|нравится больше))", re.I)
_TONE_LABEL = {"нежн": "нежный", "пастельн": "пастельный", "ярк": "яркий"}
_TONES = {key: re.compile(rf"\b{key}(?:ая|ий|ый|ое|ую|ие|ые|ых|их|ими|ыми|ой|ом|ого|ым|о)\b", re.I)
          for key in _TONE_LABEL}
_BRIGHT = re.compile(r"\b(?:(?:слишком|очень)\s+ярк(?:о|ий|ая|ие)|ярковат[оаы]?)\b")
_PRICE = re.compile(r"\b(?:дорого|дороговат[оаы]?)\b[\s.!?…😔🥹🤔🙏😅]*$")
_ADVICE = re.compile(r"Я бы выбрала вариант на фото №(\d{1,3}) — «(.+?)», (\d[\d ]{0,14}) ₽\.")


def _price_objection(history, album, cc):
    """Цена важна только в ответ на однозначный совет или до следующей суммы клиента."""
    for i in range(len(history) - 1, -1, -1):
        row = history[i]
        if row["role"] != "user":
            continue
        text = row["content"].lower()
        if re.search(r"\d", text) and catalog_mod._budget_range(text):
            break
        if not _PRICE.search(text) or re.search(r"\bне\s+(?:слишком\s+)?дорог", text):
            continue
        prev = history[i - 1] if i else None
        match = prev and prev["role"] == "assistant" and _ADVICE.match(prev["content"])
        if match and 1 <= int(match[1]) <= len(album):
            code = album[int(match[1]) - 1]
            item = cc.get(code)
            if item and item.get("title") == match[2]:
                return code, int(match[3].replace(" ", ""))
        return None, 0  # Неизвестно, какой вариант оказался дорогим.
    return None, None


def _preferences(messages, patterns):
    """Новые пожелания заменяют прежние. Явные исключения сохраняются до пересмотра."""
    wanted, excluded = set(), set()
    for msg in reversed(messages):
        positive = set()
        for clause in re.split(r"[,.;!?]|\b(?:а|но|лучше)\b", msg):
            for name, pattern in patterns.items():
                match = pattern.search(clause)
                if not match:
                    continue
                if re.search(r"\b(?:не|без|кроме|вместо|никак\w*)\b", clause[:match.start()]):
                    excluded.add(name)
                else:
                    positive.add(name)
                    excluded.discard(name)
        wanted = (positive or wanted) - excluded
    return wanted, excluded


def suggest(client, city, text):
    """Вернуть совет только на отдельный вопрос про букеты в последнем альбоме."""
    if not city or not _REQUEST.fullmatch(" ".join((text or "").strip(" .?!…").split())):
        return None
    from . import brain

    def setting(key):
        return db.get_setting(f"{key}:{client}") or ""

    if (city != db.get_city(client) or db.get_pending_order(client)
            or any(setting(key) for key in ("chosen", "cardstep", "editorder", "active_order",
                                             "activeq", "total_search", "photo_retry"))):
        return None
    last = setting("lastq")
    if last.startswith(brain.PICKUP_Q_HEAD):
        return "Сейчас выбираем магазин для самовывоза. Где вам удобнее забрать букет?"
    if last and not re.search(r"номер фото|какой (?:из |букет |вариант )?(?:вам )?(?:нравится|понравился)", last, re.I):
        return None
    cc = catalog_mod.catalog.get_city(city)
    album = setting("album_all").split(",")
    batch = (setting("photo_batch") or setting("shown")).split(",")
    # Номера продолжаются между альбомами. Не подменяем последнее фото старой подборкой.
    if not cc or not batch[0] or album[-len(batch):] != batch:
        return None
    history = [m for m in db.history(client, 60) if not m["content"].startswith(brain.STAFF_PREFIX)]
    messages = [m["content"].lower() for m in reversed(history) if m["role"] == "user"]
    if any(re.search(r"траур|похорон|помин|кладбищ|соболезн|аллерг", m) for m in messages):
        return None
    limits = next((v for m in messages if re.search(r"\d", m)
                   and (v := catalog_mod._budget_range(m))), None)
    net = setting("net_limit")
    if net.isdecimal():
        limits = (0, min(int(net), limits[1])) if limits else (0, int(net))
    elif any(brain._INCLUDES_DELIVERY.search(m) for m in messages):
        return None
    rejected, too_high = _price_objection(history, album, cc)
    if too_high == 0:
        if limits:
            return "Какой вариант показался дорогим? Напишите номер фото, чтобы я выбрала подешевле."
        return "До какой суммы подобрать вариант подешевле?"
    flowers, excluded = _preferences(messages, brain.FLOWERS)
    colors, avoid = set(), set()
    for msg in reversed(messages):
        positive, negative = brain._color_filters(msg)
        avoid = (avoid | set(negative)) - set(positive)
        colors = (set(positive) or colors) - avoid
    tones, avoid_tones = _preferences([_BRIGHT.sub("не яркие", m) for m in messages], _TONES)
    ready = brain._ready_first(client)
    options = []
    bouquet_seen = False
    for n, code in enumerate(batch, len(album) - len(batch) + 1):
        item = cc.get(code)
        section = cc.section_of(code)
        if not item or not section or section in catalog_mod.NON_BOUQUET or not item.get("title"):
            continue
        if catalog_mod.CARD_RE.search(item["title"]):
            continue
        bouquet_seen = True
        if (section == catalog_mod.READY_SECTION and not ready
                or not item.get("images") or (item.get("stock") is not None and item["stock"] <= 0)):
            continue
        price = item.get("price") or 0
        if code == rejected or too_high and price >= too_high:
            continue
        if price <= 0 or limits and not limits[0] <= price <= limits[1]:
            continue
        description = item["title"] + " " + (item.get("description") or "")
        if (brain._no_dried(client) and brain.DRIED_RE.search(description)
                or any(brain.FLOWERS[k].search(description) for k in excluded)
                or flowers and not any(brain.FLOWERS[k].search(description) for k in flowers)):
            continue
        shades = set(brain._rose_colors(description))
        if (colors and not colors & shades) or avoid & shades:
            continue
        found = {name for name, pattern in _TONES.items() if pattern.search(description)}
        if "ярк" in avoid_tones and not found:
            continue  # Не подразумеваем спокойную гамму по отсутствию слова «яркий».
        if found & avoid_tones or tones and not tones & found:
            continue
        options.append((price, n, item["title"], sorted(tones & found)))
    if not bouquet_seen:
        return None  # Для поштучных цветов нужно учитывать количество и цены разных длин.
    if not options:
        return "Из этой подборки пока не могу уверенно посоветовать букет. Подберём другие варианты?"
    price, n, title, matched = min(options)
    reason = ""
    if matched:
        reason = f" По описанию он как раз {_TONE_LABEL[matched[0]]}."
    elif len(options) > 1 and price < max(o[0] for o in options):
        reason = " Среди подходящих вариантов он самый доступный."
    elif limits:
        reason = " По цене он укладывается в ваш бюджет."
    return (f"Я бы выбрала вариант на фото №{n} — «{title}», {brain._rub(price)}.{reason} "
            "Если определились, напишите номер фото 🌸")
