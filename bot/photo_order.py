"""One current photo quote per checkout. Mutations run under the existing client lock."""
import json
import re
import secrets

from . import db
from .catalog import CARD_RE

SENT = "Отправила фотографию флористу 🌸 Она подскажет, сможем ли мы собрать такой букет, и сориентирует по стоимости."
BUDGET = "Подскажите, пожалуйста, есть ли сумма, в которую хотелось бы уложиться? Или рассчитать стоимость букета, максимально похожего на фото? 🌸"
WISH = "Что для вас важнее сохранить в букете по фото — цветовую гамму, форму или состав? 🌸"
REVISE = "Подскажите, пожалуйста, в какую сумму вам хотелось бы уложиться? Попробуем подобрать вариант в стилистике этого букета 🌸"
PRICE = "💰 Укажите стоимость букета в рублях."
OPTIONS = ("Конечно! 🌸 Какой вариант вам будет удобнее?\n"
           "1 — Пришлём фотографию готового букета. При необходимости сможем внести корректировки.\n"
           "2 — Пришлём фотографию подобранных цветов до сборки букета.")
READY = "Хорошо, пришлём вам фотографию букета по готовности 🌸"
BEFORE = "Хорошо, флорист подберёт цветы и пришлёт вам фотографию до сборки букета 🌸"
READY_MARK = "📸 ОТПРАВИТЬ ФОТО ГОТОВОГО БУКЕТА ДЛЯ СОГЛАСОВАНИЯ."
BLOCK = "⚠️ НЕ СОБИРАТЬ ДО СОГЛАСОВАНИЯ СОСТАВА С КЛИЕНТОМ."
NOTICE = "📸 Клиент просит показать состав букета до сборки.\n⚠️ Не собирать букет до согласования состава с клиентом."
MAIN = (("same", "✅ Можем повторить"), ("similar", "🌸 Можем собрать похожий"), ("take", "🙋 Отвечу сам"))
TITLES = {"same": "Букет как на фото клиента", "similar": "Букет по фото клиента с заменами",
          "manual": "Букет по фото клиента по согласованию с флористом"}
INTENT = re.compile(r"соб[еира]|повтори|тако[йгею]|похож|сколько|стои[тм]|цен[ау]|наличи|заказ|купить|приобрест|букет|как на фото|важнее|рассчит", re.I)
OTHER = re.compile(r"\b(?:чек\w*|оплатил[аи]?|квитанц\w*|скрин\w* оплаты|фото адреса|адрес на фото|вот адрес|подъезд\w*)\b", re.I)
CANCEL = re.compile(r"передумал|отмен[аи]|не (?:хочу|надо|нужно|подходит|буду)|другой букет|выбираю другой", re.I)
EXPENSIVE = re.compile(r"дорого|дешевле|рассчитывал|другую сумму|можно .{0,15}за \d|уложиться|подешевле", re.I)
PREFERENCE = re.compile(r"гамм|оттен|форм[ауые]|состав|палитр|точь-в-точь|один в один|цвет\b|цвета\b|такие же цветы|замен|размер|нежн|максимально похож|вс[её] как|обязательно|главное|роз[ыау]|пион", re.I)


def price(text):
    m = re.fullmatch(r"\s*([1-9][0-9]{0,8}|[1-9][0-9]{0,2}(?:[ \u00a0\u202f][0-9]{3}){1,2})\s*(?:₽|руб\.?|рублей|рубля|рубль)?\s*", text, re.I)
    return int(re.sub(r"\s", "", m[1])) if m else None


def rub(n):
    return f"{n:,} ₽".replace(",", " ")


def offer(q):
    amount = rub(q["price"])
    if q["kind"] == "same":
        return f"Да, можем собрать такой букет 🌸\nСтоимость — {amount}.\nОформим заказ?"
    return ("Можем собрать похожий букет, сохранив его настроение и цветовую гамму. В составе будут замены 🌸\n"
            f"Стоимость — {amount}.\nРассмотрели бы такой вариант?")


def budget(text):
    t = text.lower().strip(" .!")
    if re.search(r"\b(?:телефон|адрес|улица)\b", t) and not re.search(r"₽|руб|бюджет", t):
        return "", None
    if re.search(r"бюджет (?:не ограничен|любой)|без огранич|пока не знаю|не определил|предложите варианты", t):
        return text, None
    words = "одну две три четыре пять шесть семь восемь девять десять".split()
    for i, word in enumerate(words, 1):
        t = re.sub(rf"\b(?:{word} тысяч[иу]?|тысячи {word})\b", str(i * 1000), t)
    t = re.sub(r"(?<!\d)(\d{1,3})[ \u00a0](\d{3})\b", r"\1\2", t)
    t = re.sub(r"(\d+)\s*(?:тыс\w*|[кk])\b", r"\g<1>000", t)
    m = re.search(r"(?<![\d:./+])(?:(?:от )?(\d{1,7})\s*(?:до|[-–—])\s*)?(\d{3,7})(?![\d:./]| *са?м\b| *шт)", t)
    if m and (m[1] or re.search(r"руб|₽|бюджет|до |дороже|пределах|за |рассчитыва|максимум|улож|сумм", t)
              or t.isdigit()):
        return text, None if not m[1] and re.search(r"\bот\s*\d|около|примерно", t) else int(m[2])
    if re.search(r"сколько|рассчита|стоимост|стоит|цен[ау]|как на фото", t):
        return "Рассчитать как на фото", None
    return "", None


def current(client):
    key = db.get_setting(f"chosen:{client}") or ""
    if key.startswith("photo:"):
        q = json.loads(db.get_setting("bouquet:" + key[6:]) or "{}")
        if q.get("client") == client and q.get("id") == key[6:]:
            return q


def save(q):
    db.set_setting("bouquet:" + q["id"], json.dumps(q, ensure_ascii=False))


def invalidate(client):
    q = current(client)
    if q:
        db.del_setting("bouquet:" + q["id"])
        for key in ("chosen", "photo_item", "summary_sent", "summary_display"):
            db.del_setting(f"{key}:{client}")
        db.clear_pending_order(client)


def new(client, photo, question, context):
    q = dict(id=secrets.token_hex(8), client=client, photo=photo, original=question,
             phase="waiting", revision=0, notes=[], refs=[], wishes=[], price=None)
    for line in context:
        capture(q, line)
    return q


def capture(q, text):
    label, limit = budget(text)
    if label and (not q.get("budget") or limit or label != "Рассчитать как на фото"):
        q.update(budget=label, limit=limit)
    if PREFERENCE.search(text) and text not in q["wishes"]:
        q["wishes"].append(text)
    if text != q["original"] and text not in q["notes"]:
        q["notes"].append(text)


def marks(q):
    lines = [READY_MARK] if q.get("ready") else []
    if q.get("before"):
        lines.append("✅ Состав согласован" if q.get("approved") else BLOCK)
    return "\n".join(lines)


def apply(order, q, addons=()):
    """Only the bound offer supplies the price. Catalogue cards/packaging stay separate."""
    # An empty catalogue code is never an add-on. In particular, an empty
    # addons setting is split into ("",) by the caller.
    addons = {code for code in addons if code}
    goods = [it for it in order.get("товары", []) if isinstance(it, dict)
             and (it.get("код") in addons or CARD_RE.search(str(it.get("название") or ""))
                  or "упаковк" in str(it.get("название")).lower())]
    amount = q.get("price") or 0
    goods.insert(0, {"название": TITLES.get(q.get("kind"), TITLES["same"]), "кол-во": 1,
                     "цена_за_шт": amount, "сумма": amount, "_photo": q["id"]})
    order["товары"] = goods
    order["_photo_order"] = {k: q[k] for k in ("id", "photo", "kind", "price", "wishes", "budget",
                                             "before", "ready", "approved", "composition") if k in q}
    order["доплата"] = 0
