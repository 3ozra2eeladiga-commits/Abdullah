"""Small deterministic checks for a proposed reply, independent of the model."""
import re

# These are claims about events in the shop. Only verified application paths
# (e.g. a florist's button) can report them. Never rewrite a staff message.
_STATUS = re.compile(
    r"\b(?:заказ|заявка)\s+(?:(?:уже|успешно)\s+)*(?:подтвержд[её]н[а]?|принят[а]?|оформлен[а]?|отправлен[а]?)\b"
    r"|\b(?:я |мы )?(?:уже )?(?:отправил[аи]?|передал[аи]?|отправили|передали)\s+"
    r"(?:(?:ваш|вашу|этот|эту|вопрос|сообщение|просьбу|заявку|заказ)\s+){0,3}(?:флористу|коллегам|сотруднику)\b"
    r"|\bфлорист(?:ка)? (?:уже )?(?:подтвердил[а]?|проверил[а]?|ответил[а]?)\b", re.I)
_DISPATCH = re.compile(
    r"\bкурьер (?:уже )?(?:выехал|в пути|едет|забрал|доставил|будет у вас)\b"
    r"|\b(?:заказ|букет|композиция) (?:уже )?(?:у курьера|передан[а]? курьеру|в пути|доставлен[а]?|вруч[её]н[а]?)\b"
    r"|\bгарантир(?:ую|уем),? (?:что )?(?:доставим|привез[её]м|успеем|доставку)\b", re.I)
_STOCK = re.compile(
    r"\b(?:точно|гарантированно|конечно) (?:есть |имеется )?в наличии\b"
    r"|\b(?:этот |ваш )?(?:букет|композиция|цветы|розы|они|он[а]?) "
    r"(?:(?:есть|точно|уже|очень|будут|будет) )*(?:в наличии|свеж(?:ий|ие|ая|ими|им))\b", re.I)
_READY = re.compile(
    r"\b(?:букет|заказ|композиция) (?:уже |точно )?(?:будет )?готов(?:а|ы)?\b"
    r"|\b(?:букет|заказ|композиция) (?:уже )?(?:собран[а]?|жд[её]т вас)\b"
    r"|\b(?:точно|обязательно|гарантированно) (?:успеем|собер[её]м|доставим|привез[её]м)\b"
    r"|\b(?:привез[её]м|доставим|собер[её]м) (?:точно |ровно )?(?:к|в|через) \d", re.I)
_EARLY = re.compile(
    r"(?:^|[.!?\n])\W*(?:(?:напишите|укажите|подскажите|назовите)[, ]+(?:пожалуйста[, ]+)?)?"
    r"(?:ваше имя и (?:номер )?телефон|ваши фио|вашу фамилию|как вас зовут\?|открытку добавим\b)", re.I)
_CITY_AGAIN = re.compile(
    r"\W*(?:(?:уточните|подскажите|напишите|скажите)[, ]+(?:пожалуйста[, ]+)?)?"
    r"(?:(?:в |для )?како(?:й|м|го) город(?:е|а)?(?: (?:нужна доставка|доставить|нужен букет|нужны цветы))?"
    r"|из какого города заказ)\W*", re.I)


_QUALIFIER = re.compile(
    r"\b(?:когда|если|как только|не (?:могу|можем) (?:обещать|гарантировать)(?:,? что)?|"
    r"вы спрашиваете,?|проверим,?|уточн(?:ю|им),?)\s*(?:ваш[а]? )?$", re.I)


def _asserts(pattern, text):
    for match in pattern.finditer(text):
        prefix = re.split(r"[.?!\n]", text[:match.start()])[-1]
        if not _QUALIFIER.search(prefix):
            return True
    return False


_FUTURE_STAFF = re.compile(
    r"\bкак только (?:флорист(?:ка)?|коллега|сотрудник) (?:ответит|уточнит|проверит)\b"
    r"|\bжд[уёе]м? ответа (?:от )?(?:флориста|коллеги|сотрудника)\b", re.I)


def model_copy(text, *, routing):

    """Review only free prose before it enters the history, never card text or actual receipts."""
    if not routing and _FUTURE_STAFF.search(text):
        return "Подтверждения от флориста пока нет."
    if _asserts(_DISPATCH, text):
        answer = "Статус и время доставки нужно уточнить у флориста."
    elif _asserts(_STATUS, text):
        answer = "Подтверждения от флориста пока нет."
    elif _asserts(_READY, text):
        answer = "Готовность к этому времени сможет подтвердить флорист."
    elif _asserts(_STOCK, text):
        answer = "Наличие и свежесть цветов нужно уточнить у флориста."
    else:
        return text
    return answer + (" Передам ваш вопрос." if routing else " Позвать флориста?")


def premature(text):
    return bool(_EARLY.search(text))


def asks_city(text):
    return bool(_CITY_AGAIN.fullmatch(text))


def conflict(items, chosen, messages, method):
    """A stale checkout must be clarified, never corrected by guessing a replacement."""
    if re.fullmatch(r"[a-f0-9]{6}", chosen, re.I):
        codes = {str(item.get("код") or "").lower().strip() for item in items}
        if codes and "" not in codes and chosen.lower() not in codes:
            return "В итоге другой букет. Какой букет оставляем? Напишите номер фото 🌸"
    if method not in ("самовывоз", "доставка"):
        return ""
    # Only an explicit answer counts. A question about delivery after selecting
    # pickup does not switch the order. Ignore quoted text and inscriptions.
    for msg in reversed(messages.splitlines()):
        line = msg.strip(" .!").casefold()
        if "?" in line or line.startswith(("«", "текст открытки", "[ответ сотрудника")):
            continue
        change = re.fullmatch(r"(?:нет,? )?(?:лучше |давайте |тогда |мне )?"
                              r"(самовывоз|доставк[ау]|(?:я )?сам[а]? заберу(?: \(самовывоз\))?)", line)
        if change:
            if change[1].startswith("достав") != (method == "доставка"):
                return "Уточним способ получения букета 🌸 Доставка или самовывоз?"
            break
        if re.search(r"самовывоз|забер|достав|привез", line):
            break
    return ""
