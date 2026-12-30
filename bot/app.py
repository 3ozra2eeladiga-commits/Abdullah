"""Главный файл: запускает сервер, Telegram и связывает всё вместе.

Запуск:  python -m bot.app
"""
import datetime
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
from collections import defaultdict

from flask import Flask, Response, abort, redirect, request, send_from_directory
from waitress import serve

from . import brain, config, db, images, instagram, llm, payments, telegram_bot
from .catalog import SOURCES, catalog, in_season, selection_month
from . import delivery_quote, dialogue, offline_lab, photo_flow, photo_order as po

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("flowerbot")


def _version():
    """Короткий хэш текущего коммита — чтобы видеть, какая версия кода реально запущена на сервере."""
    try:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return subprocess.check_output(["git", "-C", root, "log", "-1", "--format=%h %s"],
                                       text=True, timeout=5).strip()
    except Exception:
        return "неизвестно"


VERSION = _version()

app = Flask(__name__)
_client_locks = defaultdict(threading.Lock)

# Клиент спрашивает о судьбе заказа: «получили?», «когда привезут?», «где заказ?», «доставили?»
STATUS_RE = re.compile(r"получил|доставил|доставлен|привез|привёз|когда\s+(?:будет|привез|достав|приед)|где\s+(?:заказ|букет|курьер)|"
                       r"статус|заказ\s+(?:принят|оформлен|готов)|курьер|едет|в\s+пути|оплат", re.I)
SORRY = "Извините, сейчас не получается ответить 🙏 Можно продолжить с флористом в этом чате."


# ---------- Куда отправлять ответ клиенту ----------

def _send_text(client, text):
    if db.get_setting("photo_manual:" + client):
        return False
    # «А пока продолжим оформление 🌸 / Для заказа нужно:» — короче, одной строкой (Абдулла: для ленивых)
    text = text.replace("А пока продолжим оформление 🌸\nДля заказа нужно:", "А пока для заказа нужно:")
    kind, cid = client.split(":", 1)
    if kind == "ig":
        return instagram.send_text(cid, text)
    else:  # tgb — бизнес-аккаунт магазина, tg — тестовый режим
        return telegram_bot.send_client(client, text)


def _send_photo(client, item):
    kind, cid = client.split(":", 1)
    if kind == "ig":
        instagram.send_photo(cid, item)
    else:
        telegram_bot.send_client_photo(client, item)


AVAIL_NOTE = ("Это примеры наших работ 🌸 "
              "Когда выберете, флорист уточнит, все ли цветы из состава сейчас в наличии.")


def _send_album(client, items, *, continuation=False):
    """Альбом букетов с номерами, которые ПРОДОЛЖАЮТСЯ в разговоре (1–10, потом 11–20…): «10» всегда однозначно
    (Абдулла). Все показанные по порядку — в album_all:{client}."""
    _cancel_hint(client)
    prev = [c for c in (db.get_setting(f"album_all:{client}") or "").split(",") if c]
    if len(prev) >= 90 and not continuation:
        prev = []                                       # очень длинный разговор — начинаем нумерацию заново
    sent = telegram_bot.send_client_album(client, items, start=len(prev)) or []
    if sent:
        db.set_setting(f"album_all:{client}", ",".join(prev + sent))
        options = json.loads(db.get_setting(f"rose_options:{client}") or "{}") if prev else {}
        groups = {it["code"]:it["sizes"] for it in items if it.get("sizes")}
        for n,code in enumerate(sent,len(prev)+1):
            if code in groups:
                options[str(n)] = [[v["code"],v["price"]] for v in groups[code]]
        if options or not prev:
            db.set_setting(f"rose_options:{client}",json.dumps(options))
    return sent


def _send_selection(client, photos, before):
    """Проверяем результат отправки до вопроса о выборе. Не считаем неотправленные фото показанными."""
    try:
        if len(photos) > 1 or (db.get_setting(f"roses:{client}") == "роза" and brain._is_piece_rose(photos[0], db.get_city(client))):
            sent = _send_album(client, photos)
        else:
            msg = telegram_bot.send_client_photo(client, photos[0])
            sent = [photos[0]["code"]] if isinstance(msg, dict) and msg.get("message_id") else []
    except Exception as exc:
        log.warning("Не удалось отправить подборку: %s", type(exc).__name__)
        sent = []
    if len(sent) < len(photos) and (sent or (
            db.get_setting(f"roses:{client}") == "роза"
            and all(brain._is_piece_rose(it, db.get_city(client)) for it in photos))):
        # Повторяем только недоставленные позиции. Уже отправленные номера сохраняются.
        retry = [it for it in photos if it["code"] not in sent]
        try:
            sent = sent + _send_album(client, retry, continuation=bool(sent))
        except Exception as exc:
            log.warning("Повтор фото: %s", type(exc).__name__)
    missing = [it["code"] for it in photos if it["code"] not in sent]
    if missing:
        db.set_setting(f"photo_retry:{client}", ",".join(missing))
    else:
        db.del_setting(f"photo_retry:{client}")
    if sent:
        db.set_setting(f"photo_batch:{client}", ",".join(sent))
    previous = list(filter(None, before["seen"].split(",")))
    db.set_setting(f"seen:{client}", ",".join(list(dict.fromkeys(previous + sent))[-200:]))
    if len(photos) > 1 or not sent or not db.get_setting(f"chosen:{client}"):
        db.set_setting(f"shown:{client}", ",".join(sent) if sent else before["shown"])
    return sent


_PHOTO_PROMISE = re.compile(
    r"вот (?:что подойд[её]т|что подобрала|варианты|несколько (?:букетов|вариантов)|букеты|подборка|фото)|"
    r"(?:отправила|прикрепила|прислала|отправляю|высылаю|прикрепляю|присылаю)\s+(?:вам\s+)?(?:фото|снимки|варианты)", re.I)


def _resume_total_search(client, city, dest, amount):
    key = f"total_search:{client}"
    state = json.loads(db.get_setting(key) or "{}")
    if not state or state.get("waiting") != dest or db.get_city(client)!=city:
        return
    db.del_setting(key)
    if db.get_setting(f"chosen:{client}") or db.get_pending_order(client) or db.is_paused(client):
        return
    left = state["total"] - amount
    reply = None
    if left > 0:
        request = state["request"]
        token = selection_month.set(brain.order_month(client))
        try:
            if brain._rose_request(request) or (db.get_setting(f"roses:{client}")=="роза" and "букет" not in request.lower()):
                reply = brain._rose_menu(client,city,request,False,net=left)
            else:
                reply = brain._photo_selection(client,city,f"Покажите букеты до {left} ₽",net=left)
        finally:
            selection_month.reset(token)
        db.set_setting(f"net_limit:{client}",str(left))
    if not reply:
        text = "Доставка занимает весь бюджет. Хотите изменить сумму или выбрать самовывоз?" if left<=0 else "На цветы остаётся " + brain._rub(left) + ". Уточнить варианты у флориста?"
    else:
        text = f"На цветы остаётся {brain._rub(left)}. " + reply.text
        if reply.photos:
            before = {k:db.get_setting(f"{k}:{client}") or "" for k in ("shown","seen")}
            sent = _send_selection(client,reply.photos,before)
            if len(sent)<len(reply.photos):
                text = _photo_problem(client,bool(sent))
            if sent:
                text = _catalog_footer(text,city)
    _send_text(client,text)
    db.add_message(client,"assistant",text)


def _section_links(city, codes):
    base = config.cities().get(city)
    cc = catalog.get_city(city)
    if not base or not cc:
        return []
    sections = {cc.section_of(code) for code in codes if code}
    paths = ("bouquets", "pop", "dofamin", "comp", "wedding", "roses", "gift", "rvg", "decor")
    return [f"{base}/{path}" for (name, _, _), path in zip(SOURCES, paths) if name in sections]


def _photo_problem(client, partial=False):
    if partial:
        text = "Часть фото не загрузилась. Напишите «повторить», и я пришлю остальные 🌸"
    else:
        text = "Не удалось отправить фотографии. Напишите «повторить», и я попробую ещё раз 🌸"
    # Ссылка помогает и при первом сбое, и при повторном. Только недоставленные позиции.
    city = db.get_city(client)
    base = config.cities().get(city)
    cc = catalog.get_city(city)
    if base and cc:
        links = _section_links(city, (db.get_setting(f"photo_retry:{client}") or "").split(","))
        if partial:
            for code in (db.get_setting(f"photo_retry:{client}") or "").split(","):
                uid = (cc.get(code) or {}).get("id")
                if uid and brain.SITE_ITEM_RE.fullmatch(f"bukid=item-{uid}"):
                    links.append(f"{base}/item?bukid=item-{uid}")
        text += f"\nПосмотреть на сайте · {city}\n" + "\n".join(links or [f"{base}/bouquets"])
        text += "\nЕсли не получится открыть фото, напишите — помогу подобрать."
    db.add_message(client, "assistant", text)
    return text


def _label(client):
    kind, cid = client.split(":", 1)
    name = telegram_bot.client_name(client)
    if kind == "tgb" and name:
        return f"👤 Клиент в Telegram: {name}"
    return {"ig": f"Инстаграм-клиент {cid}", "tgb": f"клиент Telegram {cid}",
            "tg": f"🧪 тестовый клиент (Telegram {cid})"}.get(kind, cid)


def _order_ready(o):
    """Последняя проверка перед отправкой флористу: все ключевые поля на месте.
    Независимая страховка — даже если где-то в логике ошибка, неполный заказ флористу не уйдёт."""
    if not isinstance(o, dict) or o.get("получение") not in ("доставка", "самовывоз"):
        return False
    if not o.get("товары") or not all(isinstance(it, dict) and brain._meaningful(it.get("название"))
                                      for it in o["товары"]):
        return False
    need = ["город", "заказчик", "дата", "время"]
    if o["получение"] == "доставка":
        need += ["адрес", "получатель"]
        if not (o.get("_срочно") or o.get("_время_у_получателя") or o.get("_время_уточнит_флорист")):
            span = brain._time_span(o.get("время"))
            if not span or brain._span_error(span, o.get("город")):
                return False
    return all(brain._meaningful(o.get(k)) for k in need)


def _mark_revision(previous, summary):
    if not previous or previous == summary:
        return summary
    old = set(previous.splitlines())
    return "\n".join(("✎ " + line if line and line not in old else line)
                     for line in summary.splitlines())


def _summary_yes(text):
    return bool(re.fullmatch(
        r"(?:да|ага|угу|верно|правильно|подтверждаю|оформляйте|согласен|согласна|ок(?:ей)?|вс[её] (?:верно|так|правильно)|👍)"
        r"(?:[,! .]+(?:вс[её] )?(?:верно|правильно|подтверждаю|оформляйте|спасибо|так))?[.! 👍]*", text.strip(), re.I))

def _confirm_summary(client, text, shown):
    """Принимаем только последнее показанное резюме и только прямой ответ на него."""
    if not shown or not _summary_yes(text) or not db.get_setting(f"chosen:{client}"):
        return None
    o = db.get_pending_order(client)
    if not o or brain._order_summary(o) != shown:
        return None
    db.add_message(client, "user", text)
    city = db.get_city(client) or o.get("город")
    active = po.current(client)
    if active and active.get("recheck"):
        active["recheck_final"] = True
        po.save(active)
        db.set_setting(f"summary_sent:{client}", shown)
        return brain.Reply(text=photo_flow.RECHECK_WAIT, city=city)
    check = db.get_setting(f"replacement_check:{client}")
    if check and json.loads(db.get_setting(f"phq:{check}") or "{}").get("item") == db.get_setting(f"chosen:{client}"):
        db.set_setting(f"summary_sent:{client}", shown)
        return brain.Reply(text="Данные записала 🌸 Когда флорист подтвердит замену, напишите «да» ещё раз.", city=city)
    msg = brain.DELIV_SENT_TEXT if o.get("_цена_доставки_вопрос") else brain.CHECK_SENT_TEXT
    if brain.shops_closed_now(city):
        msg = "Спасибо! Заказ записан 🌸 Флорист проверит наличие и подтвердит заказ после открытия магазина."
    return brain.Reply(text=msg, city=city, order=o)


def _format_order(order_id, client, reply):
    o = reply.order
    if not o:
        # JSON не распознался — показываем аккуратно, без «сырого кода»
        return (f"🔎 ЗАЯВКА НА ПРОВЕРКУ №{db.order_no(order_id)} (на {db.order_day(order_id)})\n{_label(client)}\n\n"
                "⚠️ Заказ не распознался автоматически. Детали — в переписке с клиентом.\n"
                "Ответьте на это сообщение, чтобы написать клиенту.")

    def val(x):
        v = str(x if x is not None else "").strip()
        return v if v not in ("", "—", "...", "…") and v.lower() not in ("null", "none") else "—"

    def given(x):  # поле реально заполнено (ИИ иногда оставляет «...» из шаблона)
        return val(x) != "—"

    pickup = o.get("получение") == "самовывоз"
    lines = [telegram_bot.city_tag(client), f"🔎 ЗАЯВКА НА ПРОВЕРКУ №{db.order_no(order_id)} (на {db.order_day(order_id)})"]
    if photo := o.get("_photo_order"):
        lines.extend(filter(None, ["📸 " + photo["id"], po.marks(photo), photo.get("composition"),
                                   " · ".join(photo.get("wishes", []))]))
    if not pickup and o.get("_gift_contact") in brain.gift_context.NOTES:
        lines.append("🎁 Сюрприз. " + brain.gift_context.NOTES[o["_gift_contact"]])
    call = ("После согласования с заказчиком позвонить" if o.get("_gift_contact") == "chat" else "Позвонить")
    if not pickup and o.get("адрес") == "узнать у получателя":
        lines.append(f"☎️ {call} получателю и уточнить адрес до выезда")
    if "Не раскрывать отправителя" in str(o.get("комментарий") or ""):
        lines.append("🔒 Не раскрывать отправителя")
    urgent = o.get("_срочно") and not pickup
    if urgent:
        lines.append("⚡ Срочная доставка · Как можно раньше")
    win = brain._delivery_window(o.get("дата"), o.get("время"), catalog.match_city(str(o.get("город") or ""))) if not pickup else ""
    when = f"{val(o.get('дата'))}, {'как можно скорее' if urgent else (win or val(o.get('время')))}"
    lines.append(f"🕒 Когда: {when}")
    if not pickup and o.get("_время_у_получателя") and o.get("_recipient_hours"):
        lines.append(f"☎️ {call} получателю — "+o["_recipient_hours"])
    lines.extend([_label(client), "━━━━━━━━━━━━━━", "🛍 ТОВАР:"])
    for it in o.get("товары", []):
        qty = it.get("кол-во", 1)
        each = it.get("цена_за_шт") or it.get("цена")
        total = it.get("сумма") or (each * qty if isinstance(each, (int, float)) else each)
        lines.append(f"   • {val(it.get('название'))} × {qty} = {val(total)} ₽")
    try:
        extra = int(o.get("доплата") or 0)
    except (TypeError, ValueError):
        extra = 0
    if extra:
        lines.append(f"   ➕ {'Собрать ПЫШНЕЕ: добавить цветов на' if extra > 0 else 'Собрать СКРОМНЕЕ: на'} "
                     f"{abs(extra)} ₽{'' if extra > 0 else ' меньше'}")
    if o.get("_call_before") and not pickup:
        lines.append(f"☎️ {call} перед выездом")
    if o.get("_closed_buds"):
        lines.append("🌹 Пожелание клиента — только закрытые бутоны")
    if given(o.get("упаковка")):
        lines.append(f"   🎀 Упаковка: {val(o['упаковка'])}")
    lines.append(f"   💰 Сумма товаров: {val(o.get('сумма_товаров'))} ₽")
    if o.get("_chat_only"):
        lines.append("💬 Заказчику не звонить. Связь только в чате.")
    lines.append("")
    if pickup:
        lines.append(f"🏪 Самовывоз — {val(o.get('город'))}, {val(o.get('адрес'))}")
    else:
        lines.append(f"🚗 Доставка — {val(o.get('город'))}, {val(o.get('адрес'))}")
        quote = o.get("_расчёт_доставки")
        if isinstance(quote, dict) and all(quote.get(k) for k in ("shop", "route", "amount")):
            lines.append(f"   Флорист сообщил клиенту — {quote['amount']} ₽ ({quote['shop']} → {quote['route']})")
        dp = str(o.get("доставка_цена") or "").strip()
        lines.append("   стоимость доставки: " + ("бесплатно" if dp == "0" else f"{dp} ₽" if dp.isdigit() else
                                                  "назовите клиенту при подтверждении" if dp == "уточнят" else val(dp)))
    if pickup:                                  # самовывоз: получателя нет — забирает сам заказчик
        lines += ["", f"👤 Заказчик: {val(o.get('заказчик'))}"]
    else:
        lines += [
            "",
            f"👤 Заказчик: {val(o.get('заказчик'))}",
            f"🎁 Получатель: {val(o.get('получатель'))}",
        ]
    if given(o.get("открытка")):
        lines.append(f"✉️ Текст открытки (написать от руки): {val(o['открытка'])}")
    if given(o.get("комментарий")):
        for part in re.split(r"[;\n]", val(o["комментарий"])):
            if brain._flower_word(part) and re.search(
                    r"\b(?:не заменя\w*|не менять|нельзя (?:замен\w*|менять)|без замен\w*)\b", part, re.I):
                lines.append(f"⚠️ Не заменять — {part.strip()}")
        lines.append(f"📝 Комментарий: {val(o['комментарий'])}")
    lines += ["━━━━━━━━━━━━━━",
              "👉 Клиенту НЕ подтверждали заказ: проверьте, есть ли букет/цветы и свежие ли они, и нажмите кнопку.",
              "Ответьте на это сообщение — текст уйдёт клиенту."]
    return "\n".join(lines)


SALAM_RE = re.compile(r"сала[мн]\w*\s*(?:у|о)?\s*але[йи]?к[уи]м|ассалам|салам\b|salam", re.I)

# Клиент просит живого человека: «свяжите с сотрудником», «хочу поговорить с менеджером», «позовите флориста».
HUMAN_REQ_RE = re.compile(
    r"(?:свяж|соедин|позов|перевед|переключ|дайте|хочу|нужен|нужна|можно|пообщат|поговор|общат)\w*[^.?!]{0,30}"
    r"(?:сотрудни|человек|оператор|менеджер|флорист|администратор|продавц|живы|живой|живому|хозяйк)"
    r"|^\W*(?:сотрудник|оператор|менеджер|человек|флорист)\W*$", re.I)
# «Перезвоните мне» — переписываться не хочет: флористу, она позвонит.
CALLBACK_RE = re.compile(r"перезвон\w*|(?:позвон\w*|набер\w*)\s+(?:мне|меня|пожалуйста)|(?:мне|меня)\s+(?:позвон\w*|набер\w*)",
                         re.I)


# Клиент недоволен ботом / запутался — сразу к флористу, не мучаем.
STUCK_RE = re.compile(r"не\s+понима\w*|не\s+понял\w*\s+(?:меня|вопрос)|ты\s+(?:бот|робот)|что\s+за\s+бот|"
                      r"тупо\w*|бред|бесполезн|достал\w*|задолбал\w*|сколько\s+можно|я\s+же\s+(?:сказал|написал)\w*"
                      r"|опять\s+то\s+же|по\s+кругу", re.I)


def _irritated_answer(text):
    """«Доставка, сколько можно спрашивать!», «Второй, я же написала!» — клиент раздражён, но ОТВЕТИЛ: продолжаем
    оформление, а не бросаем его флористу (тайный покупатель). «Не понимаю», «ты бот?», «бред» — по-прежнему флористу."""
    t = text or ""
    if re.search(r"не\s+понима|не\s+понял|бот|робот|тупо|бред|бесполезн|по\s+кругу|опять\s+то\s+же", t, re.I):
        return False
    rest = STUCK_RE.sub(" ", t)
    rest = re.sub(r"\b(?:уже|же|я|вам|вас|ну|блин|спрашивать|писать|вы|ещё|еще|раз|сто|тысячу)\b", " ", rest, flags=re.I)
    return bool(re.search(r"[А-Яа-яЁёA-Za-z0-9]{3,}|\b\d\b", rest))


def _bot_stuck(client, new_text):
    """Бот в третий раз подряд пишет то же самое — значит, не понимает клиента."""
    norm = lambda x: re.sub(r"\W+", "", (x or "").lower())[:120]
    last = [norm(m["content"]) for m in db.history(client, 10) if m["role"] == "assistant"][-4:]
    return bool(norm(new_text)) and last.count(norm(new_text)) >= 3


# Жалоба (цветы завяли, курьер опоздал, нахамили…) — бот не спорит и не продаёт: сразу флористу как срочное,
# клиенту — извинение и когда ответят (ночью — когда откроется магазин).
COMPLAINT_RE = re.compile(
    r"ужасн|отвратит|кошмарн|завял|увял|подвял|гнил|испорч|помят|поломан|сломан|осыпал|"
    r"опоздал|опоздани|не\s+привез|не\s+привёз|не\s+доставил|не\s+доставлен|до\s+сих\s+пор\s+(?:нет|не)|"
    r"обман|нахамил|хамил|хамств|грубил|нагруб|недовол|разочаров|жалоб|претензи|"
    r"верн\w*\s+(?:мне\s+)?(?:деньг|оплат)|возврат\w*\s+(?:денег|средств)|"
    r"плох(?:ие|ой|ая|о\s+собран|ого\s+качеств)|не\s+то\s+(?:привез|доставил|собрал)|\bне\s+понравил", re.I)
COMPLAINT_ABOUT_RE = re.compile(r"цвет|букет|роз|пион|тюльпан|курьер|доставк|достав|заказ|флорист|продав|магазин|"
                                r"обслуж|привез|получил|сотрудни|девушк|вас\b|ваш", re.I)


def _is_complaint(text):
    t = re.sub(r"(?:ужасно|жутко|кошмарно)\s+(?:красив|мил|нрав|довол|рад|приятн|счастлив|понрав)\w*", " ", text or "", flags=re.I)
    return bool(COMPLAINT_RE.search(t) and (COMPLAINT_ABOUT_RE.search(t) or re.search(r"жалоб|претензи|верн\w*\s+деньг", t, re.I)))


_COMPLAINT_RETRY = "Мне жаль, что так вышло. Пока не удалось передать жалобу флористу. Попробовать ещё раз?"


def _send_support(client, message):
    try:
        return telegram_bot.notify_staff_wait(client, message)
    except Exception as exc:
        log.warning("Передача обращения не подтверждена: %s", type(exc).__name__)
        return []


def _complaint(client, text, retry=False):
    """Жалоба клиента — срочно флористу (со звонком днём), бот замолкает с этим клиентом."""
    if not retry:
        db.add_message(client, "user", text)
    city = db.get_city(client)
    closed = brain.shops_closed_now(city)
    sent = _send_support(client, f"😡 ЖАЛОБА КЛИЕНТА ({_label(client)}{', ' + city if city else ''}):\n«{text}»\n"
                                 "Срочно свяжитесь с клиентом в чате или ответом на это сообщение. "
                                 "Бот с ним молчит. /resume ответом — включить бота.")
    if not sent:
        _send_text(client, _COMPLAINT_RETRY)
        # Keep the original complaint next to the retry prompt even after repeated timeouts.
        if not retry:
            db.add_message(client, "assistant", _COMPLAINT_RETRY)
        return
    if not closed:
        telegram_bot.ring(0, lambda c=client: bool(db.get_setting(f"await:{c}")), client,
                          text="😡 Жалоба клиента — срочно ответьте!")
    reply = ("Мне очень жаль, что так получилось 😔 Ваше сообщение я сразу передала флористу. "
             + (f"Сейчас магазин закрыт 🌙 — вам ответят {brain.opening_text(city)}, как только магазин откроется, "
                "и во всём разберутся." if closed else
                "Попросила связаться с вами как можно скорее.")
             + "\nЕсли можете, пришлите фото и опишите, что случилось, — всё передам 🙏")
    _send_text(client, reply)
    db.add_message(client, "assistant", reply)
    db.pause(client, config.HUMAN_PAUSE_HOURS)
    db.set_setting(f"complaint:{client}", int(time.time()))   # фото и подробности после жалобы — тоже флористу


def _complaint_open(client):
    t = db.get_setting(f"complaint:{client}")
    return bool(t and str(t).isdigit() and time.time() - int(t) < 24 * 3600)


def _to_human(client, text, saved=False, *, context=False, apologize=False):
    """Клиент просит сотрудника: всё, что он прислал (и фото), — флористу; бот замолкает. Под блокировкой.
    saved — сообщение клиента уже записано в историю."""
    buf = _photo_buf(client)
    for photo in buf.get("photos", []):
        telegram_bot.notify_staff_photo(client, photo, f"📸 Фото от клиента\n{_label(client)}")
    _save_photo_buf(client, {})
    if not saved:
        db.add_message(client, "user", text)
    city = db.get_city(client)
    closed = brain.shops_closed_now(city)
    history = [m["content"] for m in db.history(client,20) if m["role"]=="user"]
    latest = history[-1] if history else text
    question = next((t for t in reversed(history) if "?" in t), "")
    reason = text if saved else "Клиент просит связаться с сотрудником"
    if apologize:
        reason = "Клиент отказался после недопонимания. Заказ автоматически не отменён."
    if db.get_setting(f"chat_only:{client}"):
        reason += " Заказчику не звонить, только чат."
    details = f"Причина — {reason}\n\nПоследнее сообщение клиента\n«{latest}»"
    if question and question != latest:
        details += f"\n\nПоследний вопрос клиента\n«{question}»"
    if context and history[:-1]:
        details += "\n\nПредыдущие сообщения клиента\n" + "\n".join(history[:-1][-5:])[-1500:]
    sent = _send_support(client, f"🙋 {_label(client)}{', ' + city if city else ''}\n{details[:2800]}\n\nНапишите клиенту в чате или ответом на это сообщение. "
                         f"Бот молчит с ним {config.HUMAN_PAUSE_HOURS:g} ч. /resume ответом — включить бота.")
    call = bool(CALLBACK_RE.search(text or ""))
    reply = ("Хорошо, передала флористу 🌸 Она " + ("позвонит вам" if call else "напишет вам здесь") + " "
             + (f"{brain.opening_text(city)}, когда откроется магазин." if closed else "в ближайшее время.")
             + (" Если номер ещё не писали — пришлите его, пожалуйста 📞" if call and not brain.PHONE_RE.search(
                 " ".join(m["content"] for m in db.history(client, 30) if m["role"] == "user") + " " + (text or "")) else ""))
    # Без подтверждения отправки не обещаем ответ сотрудника и не оставляем клиента без бота.
    if not sent:
        reply = _RETRY_STAFF
    elif context:
        reply = ("Передала ваши сообщения флористу 🌸 Повторять всё заново не нужно."
                 + (f" Вам напишут {brain.opening_text(city)}, когда откроется магазин." if closed else ""))
        if apologize:
            reply = "Простите, что не поняла вас 🥹 " + reply
    _send_text(client, reply)
    db.add_message(client, "assistant", reply)
    if sent:
        db.pause(client, config.HUMAN_PAUSE_HOURS)


_IDENTITY = "Я Дана, помощник на основе ИИ. Заявку проверяет флорист. Хотите сразу поговорить с ним?"
_OFFER = "Давайте я передам ваши сообщения флористу, чтобы вам не пришлось объяснять всё снова. Подойдёт?"
_RETRY_STAFF = "Пока не удалось позвать флориста. Попробовать ещё раз?"
_CITY_HELP = "Если удобнее, могу позвать флориста."
_UNCONFIRMED = "Пока нет подтверждения отправки. Позвать флориста?"


def _waiting_turn(client, text):
    """Проверяем только зафиксированную отправку. Прочтение сотрудником неизвестно."""
    t = " ".join(text.casefold().split()).strip(" .!?,…")
    waiting = db.get_setting(f"await:{client}")
    if re.fullmatch(r"(?:вы )?(?:точно |уже )?передали (?:мой )?вопрос(?: флористу)?", t):
        if waiting and json.loads(db.get_setting(f"awaitmsgs:{client}") or "[]"):
            reply = "Вопрос отправлен флористу. Пока жду ответа 🌸"
        else:
            reply = _UNCONFIRMED
    elif waiting and re.fullmatch(r"(?:есть кто[- ]нибудь[?!., ]+)?я (?:всё|все|до сих пор|ещё|еще)(?: ещ[её])? жду(?: ответа)?", t):
        key = f"wait_reminder:{client}"
        if db.get_setting(key) == waiting:
            reply = "Уже напомнила флористу. Ответ придёт сюда 🌸"
        elif telegram_bot.notify_staff(client, f"Клиент всё ещё ждёт ответа. Проверьте переписку и ответьте в чате.\n{_label(client)}"):
            db.set_setting(key, waiting)
            reply = "Напомнила флористу о вашем вопросе 🌸"
        else:
            reply = "Пока не удалось отправить напоминание. Ваш вопрос остаётся в очереди."
    else:
        return False
    db.add_message(client,"user",text)
    _send_text(client,reply)
    db.add_message(client,"assistant",reply)
    return True


def _support_turn(client, text):
    t = " ".join(text.casefold().split()).strip(" .!?,…")
    previous = brain._last_bot_text(client, "")
    offered = previous in (_IDENTITY, _OFFER, _RETRY_STAFF, _COMPLAINT_RETRY) or previous.endswith((_CITY_HELP, "Позвать флориста?"))
    intent = dialogue.support_intent(text, offered)
    accepted = offered and (intent == "transfer" or t in ("да", "давайте", "позовите", "да, пожалуйста",
                                                          "подойдёт", "подойдет", "ага", "ок", "окей", "ok"))
    if previous == _COMPLAINT_RETRY and accepted:
        complaint = next((m["content"] for m in reversed(db.history(client, 4)) if m["role"] == "user"), "")
        if _is_complaint(complaint):
            _complaint(client, complaint, retry=True)
            return True
    giving_up = previous == _OFFER and re.fullmatch(r"(?:ладно,? )?ничего не (?:надо|нужно)", t)
    if (re.fullmatch(r"(?:можно |хочу )?(?:с кем[- ](?:то|нибудь) из магазина поговорить|поговорить с кем[- ](?:то|нибудь) из магазина|(?:только )?не бот(?:а)?(?:,? пожалуйста)?)", t)
            or giving_up or accepted or intent == "transfer"):
        _to_human(client, text, context=True, apologize=bool(giving_up))
        return True
    if intent == "identity":
        reply = _IDENTITY
    elif intent == "offer" or re.fullmatch(r"(?:да )?(?:нет же,? )?(?:вы|ты) (?:опять |снова )?не понял[аи]?(?: меня)?", t):
        reply = _OFFER
    elif re.fullmatch(r"(?:а )?(?:вдруг |если )?я оплачу,? а цветов (?:нет|не будет)",t):
        reply = "Сначала флорист проверит наличие цветов и подтвердит заказ 🌸"
    elif re.fullmatch(r"(?:мне )?не звоните(?:,? пожалуйста)?(?:,? я на работе)?",t):
        db.del_setting(f"call_before:{client}")
        db.set_setting(f"chat_only:{client}","1")
        reply = "Хорошо, вам пишем только сюда 🌿"
    elif re.fullmatch(r"где (?:забрать|забирать)(?: букет| заказ)? и до скольки (?:вы )?работаете",t):
        city = db.get_city(client)
        shop = db.get_setting(f"pickup_shop:{client}")
        lines = [f"{brain._shop_full(a)} · {hours}" for a,hours in brain._city_shops(city)
                 if not shop or shop in (a,brain._shop_full(a))]
        reply = "\n".join(lines) or brain.SHORT_CITY
    elif (intent == "continue" or offered and t in ("нет", "не надо", "нет, спасибо")
          or re.fullmatch(r"(?:нет,? )?флориста не надо(?:[., ]+давайте сами)?", t)):
        reply = "Хорошо, продолжим здесь 🌿 Чем помочь?"
        city = db.get_city(client)
        code = db.get_setting(f"chosen:{client}")
        pending_step = db.get_setting(f"lastq:{client}") or ""
        if (code and not db.get_pending_order(client) and not db.get_setting(f"active_order:{client}")
                and (pending_step in (brain.WAY_Q, brain.DATE_ONLY_Q, brain.TIME_Q, brain.ADDRESS_Q)
                     or pending_step.startswith(brain.PICKUP_Q_HEAD))):
            reply = "Хорошо, продолжим здесь 🌿\n" + pending_step
        item = catalog.get(code,city) if city and code else None
        qty = int(db.get_setting(f"roseqty:{client}") or 0)
        if (qty and item and brain._is_piece_rose(item,city) and not db.get_pending_order(client)
                and not db.get_setting(f"pack:{client}")):
            question = brain._after_stem_choice(client,city,item,qty)
            if question and question.startswith(brain.PACK_Q):
                db.set_setting(f"lastq:{client}",question)
                reply = f"Хорошо, продолжим здесь 🌿 Вы выбрали {item['title']} — {qty} шт.\n{question}"
    else:
        return False
    db.add_message(client,"user",text)
    _send_text(client,reply)
    db.add_message(client,"assistant",reply)
    return True


# ТЗ п.1: клиенты пишут одну мысль несколькими сообщениями («На ваш вкус» → «Главное красивый»). Ждём 2 с после
# каждого сообщения (новое — отсчёт заново), но не дольше 15 с от первого; потом отвечаем один раз на всё вместе.
PAUSE_SEC, PAUSE_MAX_SEC = 2, 15
_pending = {}
_pending_lock = threading.Lock()


# ---------- ТЗ п.11: после оформления заказ «активный» до кнопки «📦 Заказ доставлен» ----------
ACK_RE = re.compile(r"^[\W\s]*(?:ага|ок|окей|ok|хорошо|спасибо|спс|благодар\w*|понял\w*|ясно|отлично|супер|класс|"
                    r"жду|ждём|ждем|договорились|угу|да)?[\W\s]*$", re.I)
_PICKUP_READY_Q = "Готовность букета ещё не подтвердили 🌸 Уточнить у флориста?"
ACTIVE_Q = "Это вопрос по вашему текущему заказу или хотите оформить новый?\n1 — по текущему заказу\n2 — новый заказ"


def _cancel_request(text):
    return (re.search(r"\b(?:отмените|отмени|(?:хочу|прошу|нужно) отменить)\b", text, re.I)
            and not re.search(r"\b(?:не|если|можно)\b|[?]|открытк|упаковк|звонок", text, re.I))


def _staff_order_question(client, text):
    title = "Вопрос по заказу"
    if re.search(r"как (?:мне |можно )?оплатить|способ\w* оплаты|куда платить", text, re.I):
        title = "Вопрос о способе оплаты"
    elif re.search(r"\bоплатил[аи]?\b", text, re.I) and not re.search(r"\bне\b|\?|если", text, re.I):
        title = "Клиент сообщает об оплате · поступление нужно проверить"
    oid = db.get_setting(f"active_order:{client}")
    row = db.get_order(int(oid)) if oid and oid.isdigit() and not db.get_setting(f"neworder:{client}") else None
    if row and row[0] == client:
        title += f" №{db.order_no(int(oid))}"
        if re.search(r"курьер|достав|привез|привёз", text, re.I) and row[1].get("получение") == "доставка":
            span = brain._time_span(str(row[1].get("время") or ""))
            title += "\nИнтервал доставки — " + (brain._span_text(span) if span else "уточнить у клиента")
    if _cancel_request(text):
        title += "\nЕсли заказ оплачен, обсудите с клиентом возврат."
    return f"📦 {title}\n«{text}»"


def _active_order_guard(client, text):
    """True — сообщение обработано здесь (бот ответил коротко/спросил/передал флористу), дальше не идём.
    Строка — клиент выбрал «новый заказ»: обработать эту его фразу как обычно."""
    oid = db.get_setting(f"active_order:{client}")
    if not oid or db.get_setting(f"neworder:{client}"):
        return False
    t = (text or "").strip()
    aq = db.get_setting(f"activeq:{client}")
    if aq and db.history(client, 1) == [{"role": "assistant", "content": _PICKUP_READY_Q}]:
        if re.fullmatch(r"(?:да|давайте|уточните)(?:,? пожалуйста)?[.! ]*", t, re.I):
            t = "1"  # штатная передача вопроса по текущему заказу
        elif re.fullmatch(r"(?:нет|не надо|не нужно)(?:,? спасибо)?[.! ]*", t, re.I):
            db.del_setting(f"activeq:{client}")
            reply = "Хорошо, дождитесь подтверждения готовности перед поездкой 🌸"
            db.add_message(client, "user", t)
            _send_text(client, reply)
            db.add_message(client, "assistant", reply)
            return True
        else:
            # Новый вопрос не означает согласие переслать предыдущий.
            db.del_setting(f"activeq:{client}")
            aq = None
    if (not aq and oid.isdigit() and db.get_setting(f"ostatus:{oid}") == "check"
            and re.fullmatch(r"(?:я )?(?:уже )?(?:могу|можно) (?:уже )?(?:ехать|выезжать|забирать(?: букет| заказ)?)[?!. ]*", t, re.I)):
        row = db.get_order(int(oid))
        if row and row[0] == client and row[1].get("получение") == "самовывоз":
            db.add_message(client, "user", t)
            if _send_text(client, _PICKUP_READY_Q):
                db.set_setting(f"activeq:{client}", t)
                db.add_message(client, "assistant", _PICKUP_READY_Q)
            return True
    if ACK_RE.fullmatch(t):                          # «ага», «спасибо», смайлик — новый диалог не начинаем
        if re.search(r"спасибо|спс|благодар", t, re.I):
            _send_text(client, "Вам спасибо 🌸")
        elif (re.fullmatch(r"да[.!]*", t, re.I) and oid.isdigit()
              and db.get_setting(f"ocheck:{client}") == oid
              and db.get_setting(f"ostatus:{oid}") == "check"
              and not db.get_setting(f"activeq:{client}")):
            row = db.get_order(int(oid))
            if row and row[0] == client:
                number = db.order_no(int(oid))
                day = db.order_day(int(oid))
                _send_text(client, f"Заявка №{number} (на {day}) уже записана 🌸 Ждём подтверждения флориста.")
        db.add_message(client, "user", t)
        return True
    if aq:
        if re.match(r"^\W*(?:1\b|по\s+текущ|текущ|этот|по\s+заказ)", t, re.I):
            db.del_setting(f"activeq:{client}")
            sent = telegram_bot.notify_staff_wait(client, _staff_order_question(client, aq) +
                                                  "\nОтветьте клиенту в чате магазина.")
            if sent:
                db.pause(client, config.HUMAN_PAUSE_HOURS)
            reply = "Передала флористу 🌸 Ответит вам здесь в ближайшее время."
            if not sent:
                reply = "Не удалось подтвердить передачу вопроса. Пожалуйста, свяжитесь с магазином напрямую."
            elif _cancel_request(aq):
                reply = "Передала просьбу об отмене флористу. Дождитесь подтверждения отмены 🌸"
            elif not re.search(r"\b(?:не|если|можно)\b|[?]", aq, re.I) and re.search(r"\b(?:изменить|измените|поменять|поменяйте|перенести|перенесите|заменить|замените)\b", aq, re.I):
                reply = "Передала флористу просьбу об изменении 🌸 Изменение пока не подтверждено. Дождитесь ответа флориста."
            _send_text(client, reply)
            return True
        if re.match(r"^\W*(?:2\b|нов)", t, re.I):
            db.del_setting(f"activeq:{client}")
            db.set_setting(f"neworder:{client}", "1")
            return aq                                # дальше — обычное оформление нового заказа (с первой фразы)
        _send_text(client, ACTIVE_Q)
        return True
    db.set_setting(f"activeq:{client}", t[:300])
    db.add_message(client, "user", t)
    _send_text(client, ACTIVE_Q)
    return True


REVIEW_Q = ("Оцените, пожалуйста, заказ — ответьте одной цифрой:\n"
            "5 — отлично 🤩\n4 — хорошо 🙂\n3 — нормально 😐\n2 — плохо 😕\n1 — очень плохо 😞")
REVIEW_REPLY = {
    5: "Спасибо огромное! 🥰 Очень рады, что всё понравилось — для нас это лучшая награда 💐 Ждём вас снова!",
    4: "Спасибо за оценку! 🌸 Рады, что понравилось. Если что-то можно было сделать ещё лучше — напишите, "
       "мы обязательно учтём.",
}
REVIEW_WHY = ("Нам очень жаль, что так получилось 😔 Расскажите, пожалуйста, что было не так? "
              "Мы обязательно разберёмся и постараемся всё исправить.")
REVIEW_THANKS = "Спасибо, что рассказали 🙏 Передала флористу — мы разберёмся и свяжемся с вами."
REVIEW_GOOD_RE = re.compile(r"отличн|супер|класс|прекрасн|восторг|шикарн|великолепн|понравил|красив|спасибо|👍|❤|🔥|😍|🥰", re.I)
REVIEW_BAD_RE = re.compile(r"плох|ужас|\bне\s+понрав|разочар|завял|вял|опоздал|\bне\s+то\b|кошмар|отврат|"
                           r"\b(?:цветы|розы|стебли)\s+(?:сломаны|несвежие)\b|\bбукет\s+(?:совсем\s+)?(?:не\s+как\s+на\s+фото|не\s+тот)\b|"
                           r"\bне\s+(?:привезли|положили)\s+открытку\b|👎|😡|😞", re.I)


def _save_review(order_id, score, why=""):
    try:
        old = json.loads(db.get_setting(f"rev:{order_id}") or "{}")
    except ValueError:
        old = {}
    old.update({"s": score, "ts": int(time.time())})
    if why:
        old["why"] = why
    db.set_setting(f"rev:{order_id}", json.dumps(old, ensure_ascii=False))


def _review_reply(client, text):
    """Отзыв после «📦 Заказ доставлен»: цифра 1–5. 4–5 — благодарим; 1–3 — спрашиваем, что не так, и ответ
    отправляем флористу. Пришло что-то другое — обычный разговор (отзыв больше не ждём)."""
    t = (text or "").strip()
    oid = db.get_setting(f"reviewwhy:{client}")
    if oid:                                              # клиент объясняет, почему плохо
        db.del_setting(f"reviewwhy:{client}")
        try:
            score = json.loads(db.get_setting(f"rev:{oid}") or "{}").get("s", "?")
        except ValueError:
            score = "?"
        _save_review(int(oid), score, t)
        db.add_message(client, "user", t)
        _send_text(client, REVIEW_THANKS)
        db.add_message(client, "assistant", REVIEW_THANKS)
        telegram_bot.notify_staff_wait(client, f"😔 Плохой отзыв по заказу №{db.order_no(int(oid))}: {score} из 5 "
                                               f"({_label(client)})\nПричина: «{t}»\nСвяжитесь с клиентом.")
        return True
    oid = db.get_setting(f"review:{client}")
    if not oid:
        return False
    db.del_setting(f"review:{client}")
    m = re.fullmatch(r"\D{0,15}?([1-5])(?:\s*(?:из\s*5|/\s*5|⭐+|звезд\w*|балл\w*))?\W{0,5}", t, re.I)
    score = int(m.group(1)) if m else None
    rest = ""
    if score is None:
        if REVIEW_BAD_RE.search(t):
            score, rest = 2, t                           # сразу написал, что плохо — это и есть причина
        elif REVIEW_GOOD_RE.search(t) and len(t) <= 80:
            score = 5
        else:
            return False
    oid = int(oid)
    _save_review(oid, score, rest)
    db.add_message(client, "user", t)
    if score >= 4:
        _send_text(client, REVIEW_REPLY[score])
        db.add_message(client, "assistant", REVIEW_REPLY[score])
        telegram_bot.notify_staff(client, f"{'⭐' * score} Отзыв по заказу №{db.order_no(oid)}: {score} из 5 "
                                          f"({_label(client)})" + (f"\n«{t}»" if not m else ""))
        return True
    if rest:
        _send_text(client, REVIEW_THANKS)
        db.add_message(client, "assistant", REVIEW_THANKS)
        telegram_bot.notify_staff_wait(client, f"😔 Плохой отзыв по заказу №{db.order_no(oid)} ({_label(client)}):\n"
                                               f"«{t}»\nСвяжитесь с клиентом.")
        return True
    db.set_setting(f"reviewwhy:{client}", oid)
    _send_text(client, REVIEW_WHY)
    db.add_message(client, "assistant", REVIEW_WHY)
    return True


def _review_digit_choice(client, text):
    """Разводит цифру, когда одновременно ждём оценку и выбор фото.

    Возвращает ``(handled, replacement)``. replacement нужен, когда клиент
    подтвердил, что прежняя цифра была номером фотографии.
    """
    key = f"reviewdigit:{client}"
    pending = db.get_setting(key)
    if pending:
        try:
            digit = int(pending)
        except (TypeError, ValueError):
            db.del_setting(key)
            return False, text
        t = (text or "").strip()
        if re.search(r"\b(?:оценк\w*|звезд\w*|балл\w*)\b", t, re.I):
            db.del_setting(key)
            return _review_reply(client, str(digit)), text
        if re.search(r"\b(?:фото|фотограф\w*|букет\w*|вариант\w*|номер\w*)\b", t, re.I):
            db.del_setting(key)
            return False, f"фото {digit}"
        _send_text(client, f"Уточните, пожалуйста: {digit} — это номер фотографии или оценка заказа? 🌸")
        return True, text

    m = re.fullmatch(r"\W*([1-5])\W*", text or "")
    album = [c for c in (db.get_setting(f"album_all:{client}") or "").split(",") if c]
    if (m and db.get_setting(f"review:{client}") and not db.get_setting(f"chosen:{client}")
            and int(m.group(1)) <= len(album)):
        digit = int(m.group(1))
        db.set_setting(key, digit)
        _send_text(client, f"Уточните, пожалуйста: {digit} — это номер фотографии или оценка заказа? 🌸")
        return True, text
    return False, text


def on_delivered(order_id, action):
    """Кнопка «📦 Заказ доставлен»: заказ больше не активный — следующее сообщение клиента начинает новый диалог."""
    row = db.get_order(order_id)
    if not row:
        return "Заявка не найдена."
    client, _o = row
    if str(db.get_setting(f"active_order:{client}") or "") == str(order_id):
        db.del_setting(f"active_order:{client}")
        db.del_setting(f"neworder:{client}")
        db.del_setting(f"activeq:{client}")
    if db.get_setting(f"odelivered:{order_id}"):
        return f"📦 Заказ №{db.order_no(order_id)} уже отмечен доставленным"
    db.set_setting(f"odelivered:{order_id}", "1")
    # Клиенту — короткое спасибо (Абдулла): заказ доставлен / выдан, ждём снова.
    pickup = str((_o or {}).get("получение") or "").lower().startswith("самовывоз")
    shop = f" {config.SHOP_NAME}" if config.SHOP_NAME else " нас"
    text = (f"Ваш заказ №{db.order_no(order_id)} {'выдан' if pickup else 'доставлен'} 🌸 "
            f"Спасибо, что выбрали{shop}! Будем рады видеть вас снова 💐\n\n" + REVIEW_Q)
    try:
        _send_text(client, text)
        db.add_message(client, "assistant", text)
        db.set_setting(f"review:{client}", order_id)        # ждём оценку 1–5
        db.del_setting(f"reviewwhy:{client}")
    except Exception:
        log.exception("Не отправилось спасибо клиенту %s", client)
        return f"📦 Заказ №{db.order_no(order_id)} отмечен, но сообщение клиенту не ушло"
    return f"📦 Заказ №{db.order_no(order_id)} доставлен — клиенту написали «спасибо»"


# Прислали букеты, а клиент 2 минуты молчит — спрашиваем, удалось ли подобрать (Абдулла/Маша).
ALBUM_NUDGE_SEC = 120   # 2 минуты (Абдулла)
ALBUM_NUDGE = "Кстати, любой букет из подборки мы можем собрать побольше или поменьше, под ваш бюджет 🌸"
_last_incoming = {}
_size_hints = {}
_hint_lock = threading.Lock()


def _cancel_hint(client):
    with _hint_lock:
        timer = _size_hints.pop(client, None)
        if timer:
            timer.cancel()


def _can_hint(client, batch):
    return (batch and db.get_setting(f"photo_batch:{client}") == batch
            and db.get_setting(f"shown:{client}") == batch
            and not db.is_paused(client) and not db.get_pending_order(client)
            and not po.current(client)
            and not any(db.get_setting(f"{key}:{client}") for key in
                        ("chosen", "cardstep", "photo_retry", "summary_sent")))


def _album_nudge(client, turn, batch=None, timer=None):
    with _client_locks[client]:
        with _hint_lock:
            if timer is None or _size_hints.get(client) is not timer:
                return
            del _size_hints[client]
        try:
            if (_can_hint(client, batch) and _last_incoming.get(client) == turn
                    and _send_text(client, ALBUM_NUDGE)):
                db.add_message(client, "assistant", ALBUM_NUDGE)
        except Exception as exc:
            log.warning("Подсказка о размере: %s", type(exc).__name__)


def _schedule_hint(client, batch, turn):
    if not _can_hint(client, batch):
        return

    def fire():
        _album_nudge(client, turn, batch, timer)

    timer = threading.Timer(ALBUM_NUDGE_SEC, fire)
    timer.daemon = True
    with _hint_lock:
        if _last_incoming.get(client) != turn:
            return
        old = _size_hints.get(client)
        if old:
            old.cancel()
        _size_hints[client] = timer
    timer.start()


# Медленный sendChatAction не должен останавливать приём следующих сообщений.
_typing_slots = threading.BoundedSemaphore(4)


def _show_typing(client):
    try:
        telegram_bot.typing(client)
    except Exception:
        pass
    finally:
        _typing_slots.release()


def deliver_debounced(client, text, from_staff=False, quote="", question_id=None, staff_name=""):
    _last_incoming[client] = time.monotonic_ns()
    _cancel_hint(client)
    if from_staff or db.get_setting("photo_manual:" + client) or po.current(client) or _photo_buf(client).get("asked_city"):
        return deliver(client, text, from_staff=from_staff, quote=quote, question_id=question_id, staff_name=staff_name)
    now = time.time()
    with _pending_lock:
        b = _pending.setdefault(client, {"texts": [], "quote": "", "first": now, "timer": None})
        b["texts"].append(text)
        if quote:
            b["quote"] = quote
        if b["timer"]:
            b["timer"].cancel()
        delay = max(0.1, min(PAUSE_SEC, b["first"] + PAUSE_MAX_SEC - now))
        b["timer"] = threading.Timer(delay, _flush_pending, args=(client,))
        b["timer"].daemon = True
        b["timer"].start()
    if client.startswith(("tg:", "tgb:")) and _typing_slots.acquire(blocking=False):
        try:
            threading.Thread(target=_show_typing, args=(client,), daemon=True).start()
        except RuntimeError:
            _typing_slots.release()


def _flush_pending(client):
    with _pending_lock:
        b = _pending.pop(client, None)
    if b and b["texts"]:
        deliver(client, "\n".join(t for t in b["texts"] if t), quote=b["quote"])


def _compare_photos(client, text):
    if not client.startswith(("tg:", "tgb:")) or db.get_setting(f"cardstep:{client}"):
        return False
    if not re.search(r"сравн|отлич|разниц|дешевле|дороже|какой лучше|выбираю между",text,re.I) and not re.fullmatch(
            r"\W*(?:фото\s*)?№?\s*\d{1,2}\s+или\s+№?\s*\d{1,2}\s*\?",text,re.I):
        return False
    if re.search(r"достав|интервал|время|\d[:.]\d|\d\s*(?:см|руб|шт|₽)",text,re.I):
        return False
    nums = [int(x) for x in re.findall(r"(?<!\d)\d{1,2}(?!\d)", text)]
    album = db.get_setting(f"album_all:{client}")
    if not album or len(nums)!=2 or len(set(nums))!=2:
        return False
    codes = album.split(",")
    city = db.get_city(client)
    items = [catalog.get(codes[n-1],city) if 1<=n<=len(codes) else None for n in nums]
    if not all(it and it.get("price") and it.get("images") for it in items):
        _send_text(client,"Не нашла оба фото. Уточните номера из подборки 🌸")
        return True
    sent = [telegram_bot.send_client_album(client,[it],start=n-1) for n,it in zip(nums,items)]
    diff = items[0]["price"] - items[1]["price"]
    lines = [f"№{n} · {it['title']} — {brain._rub(it['price'])}" for n,it in zip(nums,items)]
    lines.append(f"№{nums[1 if diff>0 else 0]} дешевле на {brain._rub(abs(diff))}." if diff else "Цена одинаковая.")
    if not all(sent):
        lines.append("Не все фотографии загрузились.")
    lines.append("Какой вариант нравится? Напишите номер фото 🌸")
    answer = "\n".join(lines)
    db.add_message(client,"user",text)
    db.add_message(client,"assistant",answer)
    _send_text(client,answer)
    return True


def _zoom_photo(client, text, quote):
    if (not client.startswith(("tg:", "tgb:")) or not re.search(
            r"\b(?:покрупнее|крупнее|поближе|увеличьте|увеличь|крупным планом)\b",text,re.I)
            or re.search(r"собер|сдела|пышнее|размер букета|количеств|не надо",text,re.I)
            or (db.get_setting(f"cardstep:{client}") or "").startswith(("ask","confirm:"))):
        return False
    album = (db.get_setting(f"album_all:{client}") or "").split(",")
    if not album[0]:
        return False
    city = db.get_city(client)
    number = re.search(r"(?<!\d)(\d{1,2})(?!\d)",text)
    idx = int(number[1])-1 if number else -1
    if not number:
        refs = brain._picked_from_caption(quote,city) if quote else []
        code = refs[0]["code"] if refs else (None if quote else db.get_setting(f"chosen:{client}"))
        if code in album:
            idx = len(album)-1-album[::-1].index(code)
        elif not quote and len(album)==1:
            idx = 0
    if not 0 <= idx < len(album):
        _send_text(client,"Какое фото показать крупнее? Напишите, например, «фото 1 покрупнее» или ответьте на снимок 🌸")
        return True
    item = catalog.get(album[idx],city)
    if not item or not item.get("images"):
        _send_text(client,"Это фото сейчас недоступно. Уточнить у флориста?")
        return True
    if not telegram_bot.send_client_album(client,[item],start=idx):
        _send_text(client,f"Не удалось отправить фото №{idx+1}. Попробуйте ещё раз 🌸")
    return True


def _resume_album(client, text):
    """После обрыва между «подбираю» и ответом Telegram выбор ещё не сделан."""
    ping = re.fullmatch(
        r"\W*(?:ал+о+|ау+|(?:ну[ ,]+)?(?:(?:вы|ты) )?(?:мне )?не (?:отправ|скин|присл)\w* (?:мне )?"
        r"(?:букет|цвет|вариант|фото)\w*|вы (?:тут|здесь|там)|я жду|ну что|где варианты|ничего нет|"
        r"я (?:ещ[её] )?ничего не выбрал[аи]?)\W*|\s*\?+\s*", text, re.I)
    where = re.fullmatch(
        r"\W*(?:(?:ну|а)\W+)?где (?:же )?(?:сами )?(?:цветы|букеты|фото(?:графии)? (?:букетов|цветов))\W*",
        " ".join(text.split()), re.I)
    if not where and not ping and not re.fullmatch(r"\s*\d{1,2}\s*", text):
        return None
    if (any(db.get_setting(f"{k}:{client}") for k in
            ("chosen", "cardstep", "editorder", "active_order", "await", "ownref"))
            or db.get_pending_order(client)):
        return None
    city = db.get_city(client)
    if not city:
        return None
    album = db.get_setting(f"album_all:{client}")
    batch = db.get_setting(f"photo_batch:{client}")
    missing = db.get_setting(f"photo_retry:{client}")
    shown = db.get_setting(f"shown:{client}") or ""
    last = db.get_setting(f"lastq:{client}")
    # Старые диалоги могли сохранить только список намеченных фото.
    interrupted = not album and not batch and (missing or ("," in shown and brain._night_target(client)))
    if last and last != brain.WAY_Q and not ((ping or where) and interrupted) and not (where and batch):
        return None
    if interrupted or (ping and missing) or (where and (batch or missing)):
        if interrupted and shown:
            db.del_setting(f"shown:{client}")
            if not missing:
                db.set_setting(f"photo_retry:{client}", shown)
        reply = brain._photo_selection(client, city, "Повторить")
        if not reply or not reply.photos:
            reply = brain.Reply(city=city, text="Пока не удалось загрузить фото. Какие цветы вам нравятся? 🌸")
        else:
            reply.text = "Я здесь 🌸 Какой вариант вам нравится? Ответьте на фото."
    elif ping and batch and (album or shown):
        reply = brain.Reply(city=city, text="Я здесь 🌸 Видите фото? Напишите номер или «не вижу фото».")
    else:
        return None
    db.del_setting(f"lastq:{client}")
    db.add_message(client, "user", text)
    db.add_message(client, "assistant", reply.text)
    return reply


def _correct_selection(client, text):
    if (db.get_setting(f"cardstep:{client}") or db.get_setting(f"chosen:{client}")
            or db.get_pending_order(client) or db.get_setting(f"editorder:{client}")):
        return None
    city = db.get_city(client)
    repeated = re.fullmatch(r"я (?:же )?(?:уже )?(?:сказал|написал|указывал)[аи]?\W+(.+?)\W*", text.strip(), re.I)
    wrong = brain.ROSE_CORRECTION.fullmatch(text.strip())
    if repeated and repeated[1].casefold() in {c.casefold() for c in catalog.city_names}:
        target = catalog.match_city(repeated[1])
        if not target or city and target != city:
            return None
        city = target
        db.set_city(client,city)
    elif not wrong:
        return None
    if not city:
        db.add_message(client,"user",text)
        db.add_message(client,"assistant",brain.SHORT_CITY)
        return brain.Reply(text=brain.SHORT_CITY)
    users = [m["content"] for m in db.history(client,20) if m["role"]=="user"]
    budget = next((v for msg in reversed(users) if (v := brain.catalog_budget(msg))), None)
    rose = wrong or db.get_setting(f"roses:{client}") == "роза" or any(brain._rose_request(m) for m in users[-3:])
    if rose:
        request = next((msg for msg in reversed(users) if brain._rose_request(msg)), "розы")
        reply = brain._rose_menu(client, city, request, False, net=budget or None, original_text=text)
        if not reply or not reply.photos:
            return reply
        if wrong:
            reply.text = "Извините за путаницу. Вот розы поштучно 🌹 " + (
                reply.text if budget or db.get_setting(f"roseqty:{client}") else
                "Цена под каждым фото за 1 шт. На какую сумму посчитать, сколько роз получится?")
    else:
        reply = brain._photo_selection(client,city,"покажите букеты",net=budget) if budget else None
        if not reply:
            cc = catalog.get_city(city)
            items = cc.relevant_items(brain._catalog_query(db.history(client,20)), bouquets_only=True,
                                      limit=brain.MIN_OPTIONS, ready_first=brain._ready_first(client,text)) if cc else []
            if not items:
                return None
            reply = brain.Reply(text="Напишите номер понравившегося фото.", photos=items,city=city)
        db.add_message(client,"user",text)
    if repeated:
        reply.text = f"Извините за повтор. {city} 🌸 {reply.text}\n{_CITY_HELP}"
    db.del_setting(f"lastq:{client}")
    db.add_message(client,"assistant",reply.text)
    return reply


_question_lock = threading.Lock()


def _ask_staff(client, reply, text):
    """Получаем подтверждение отправки до обещания клиенту. Вызывается под блокировкой клиента."""
    if reply.delivery_dest and delivery_quote.notify(client, reply.delivery_dest, _label(client), text):
        return True
    if reply.handoff:
        detail = f"Вопрос: {reply.question}\n" if reply.question else ""
        sent = telegram_bot.notify_staff_wait(client, f"🙋 Клиент просит живого сотрудника ({_label(client)}).\n"
                                              f"{detail}Последнее сообщение: {text}\n"
                                              "Бот замолчал с ним на сутки. Ответьте клиенту в Директе "
                                              "или ответом на это сообщение. /resume — включить бота обратно.")
        if sent:
            db.pause(client, 24)
        return bool(sent)
    with _question_lock:
        qid = int(db.get_setting("q_seq") or 0) + 1
        db.set_setting("q_seq", qid)
    buttons = None
    hint = "Ответьте на это сообщение — бот передаст ответ клиенту."
    if reply.question.rstrip().endswith("?"):
        buttons = [[{"text": QUESTION_ACTIONS[a], "callback_data": f"q:{a}:{qid}"} for a in row]
                   for row in (("yes", "no"), ("other",))]
        hint = "Нажмите кнопку или ответьте на это сообщение — бот передаст клиенту."
    sent = telegram_bot.notify_staff_wait(client, f"❓ ВОПРОС ОТ БОТА\n{_label(client)}\n\n{reply.question}\n\n{hint}",
                                          buttons=buttons, question_id=qid)
    if sent:
        data = {"client": client, "q": reply.question, "city": db.get_city(client),
                "start": db.get_setting(f"hist_from:{client}"), "chosen": db.get_setting(f"chosen:{client}")}
        db.set_setting(f"q:{qid}", json.dumps(data, ensure_ascii=False))
    return bool(sent)


def _current_question(client, qid):
    data = json.loads(db.get_setting(f"q:{qid}") or "{}")
    if (data.get("client") != client or db.get_setting(f"q_done:{qid}")
            or not db.get_setting(f"await:{client}")
            or data.get("start") != db.get_setting(f"hist_from:{client}")
            or data.get("city") != db.get_city(client)
            or data.get("chosen") and data["chosen"] != db.get_setting(f"chosen:{client}")):
        return False
    return any(str(m.get("qid")) == str(qid)
               for m in json.loads(db.get_setting(f"awaitmsgs:{client}") or "[]"))


# These complete utterances are social turns, not data, actions or authorizations.
# Deliberately do not match substrings such as «Спасибо, беру №2» or «Да, спасибо».
_COURTESY_WORD = r"(?:спасибо|спс|благодарю|большое спасибо|спасибо большое|огромное спасибо|спасибо огромное|спасибо вам|вам спасибо|спасибо за (?:фото|фотографии|помощь|варианты|подборку))"
_PAUSE_WORD = r"(?:минутку|секундочку|секунду|одну минуту|я подумаю|подумаю|я посмотрю|посмотрю|я пока посмотрю|пока посмотрю|я ещё выбираю|ещё выбираю)"
_UNCLEAR_WORD = r"(?:что|непонятно|ничего не поня(?:л|ла)|не поня(?:л|ла)|не понимаю|уточните|в смысле|что вы имеете в виду|о ч[её]м вы)"
_LIGHT_REACTION = re.compile(r"[\s.!?,…🌸💐🌷🌹🙏❤️♥❤☺😊🙂🥰😍✨]+")


def _small_customer_turn(client, text, quote=""):
    """Respond without mutating the draft, waiting state, or actual preceding prompt."""
    t = " ".join((text or "").casefold().replace("ё", "е").split()).strip(" .!?,…🌸💐🌷🌹🙏❤️♥❤☺😊🙂🥰😍✨")
    if re.fullmatch(_COURTESY_WORD, t):
        if (db.get_setting(f"album_all:{client}") or db.get_setting(f"shown:{client}")) and not any(
                db.get_setting(f"{key}:{client}") for key in ("chosen", "cardstep", "active_order", "await")
        ) and not db.get_pending_order(client):
            return "Пожалуйста 🌸 Если какой-то вариант понравится, напишите номер фото или ответьте на него."
        return "Пожалуйста 🌸"
    if re.fullmatch(_PAUSE_WORD.replace("ё", "е"), t) or re.fullmatch(r"(?:спасибо|благодарю),? (?:я )?(?:подумаю|посмотрю)", t):
        return "Конечно, не торопитесь. Если появится вопрос, напишите 🌸"
    if not quote and not re.fullmatch(r"\s*[?]+\s*", text or "") and (
            re.fullmatch(_UNCLEAR_WORD, t) or bool(text and _LIGHT_REACTION.fullmatch(text))):
        return "Подскажите, пожалуйста, что именно уточнить?"
    if not quote and re.fullmatch(r"\s*[?]+\s*", text or "") and not (
            db.get_setting(f"photo_retry:{client}") and brain._last_bot_text(client, "").startswith(
                ("Часть фото не загрузилась", "Не удалось отправить фотографии"))):
        return "Подскажите, пожалуйста, что именно уточнить?"
    return None


def deliver(client, text, from_staff=False, quote="", question_id=None, staff_name=""):
    """Главная функция: сообщение (от клиента или от сотрудника) -> ответ клиенту.
    quote — текст сообщения, на которое клиент ответил (reply), для распознавания букета."""
    turn = _last_incoming[client] = time.monotonic_ns()
    _cancel_hint(client)
    secret = None if from_staff else config.secret_reply_for(text)
    if secret:  # никогда не сохранять служебную команду в карточке
        if not db.get_setting("photo_manual:" + client):
            _send_text(client, secret)
        return
    with _client_locks[client]:
        if not from_staff and db.get_setting("photo_manual:" + client):
            _manual_message(client, text)
            return
        if not from_staff and not db.is_paused(client) and not _photo_buf(client):
            active = po.current(client)
            if active:
                # A courtesy/support/payment turn does not resume a stale bouquet.
                photo_flow.observe_return(active, text, _send_text,
                    continuing=(not _small_customer_turn(client, text, quote)
                                and not _is_complaint(text)
                                and not (CALLBACK_RE.search(text or "") or HUMAN_REQ_RE.search(text or ""))),
                    final_confirmation=bool(db.get_setting(f"summary_sent:{client}") and _summary_yes(text)))
            if (active and not quote and (brain._delivery_price_question(text) or db.get_setting(f"delivq_need:{client}"))
                    and catalog.match_city(text) in (None, db.get_city(client))):
                # Reuse the delivery inquiry within the known shop before photo budget parsing.
                fare = _photo_delivery_reply(client, db.get_city(client), text)
                if fare:
                    db.add_message(client, "user", text)
                    if text not in active["notes"] and text != active["original"]:
                        active["notes"].append(text)
                        photo_flow.refresh(active)
                    photo_flow.say(client, fare.text, _send_text)
                    return
            if active and photo_flow.turn(active, text, _send_text):
                return
        if from_staff and question_id and not _current_question(client, question_id):
            return False
        shown = db.get_setting(f"summary_sent:{client}")
        skip_review = False
        if not from_staff:
            handled, new_text = _review_digit_choice(client, text)
            if handled:
                return
            skip_review = new_text != text
            text = new_text
        if not from_staff and not skip_review and _review_reply(client, text):
            return                                           # оценка после доставки (1–5) и «почему плохо»
        if not from_staff and not db.is_paused(client):
            small_reply = _small_customer_turn(client, text, quote)
            if small_reply:
                _send_text(client, small_reply)
                return
        if shown:
            db.del_setting(f"summary_sent:{client}")
        # Ответ на «1 — покажу другие варианты / 2 — флорист подберёт замену» (после «🤖 Вернуть бота»).
        if not from_staff and not db.is_paused(client) and db.get_setting(f"resumeq:{client}"):
            db.del_setting(f"resumeq:{client}")
            if re.fullmatch(r"\W*(?:2|два|второе|втор\w*)\W*", text or "", re.I) or re.search(r"флорист|человек|сотрудник|сам[аи]\s+подбер", text or "", re.I):
                _to_human(client, f"(после «нет в наличии» клиент выбрал: пусть флорист подберёт замену) {text}")
                return
            if re.fullmatch(r"\W*(?:1|один|первое|перв\w*|да|давайте|покажите|покажи)\W*", text or "", re.I):
                text = "покажите другие похожие варианты букетов"
        if not from_staff and not quote:
            card_step = db.get_setting(f"cardstep:{client}")
            if not card_step and _waiting_turn(client, text):
                return
            previous = brain._last_bot_text(client, "")
            followup = previous in (_UNCONFIRMED, _RETRY_STAFF, _COMPLAINT_RETRY)
            if ((not card_step or previous in (_RETRY_STAFF, _COMPLAINT_RETRY))
                    and (not db.is_paused(client) or followup) and _support_turn(client, text)):
                return
            if (not card_step and not db.is_paused(client) and db.get_setting(f"lastq:{client}") == brain.WAY_Q
                    and not db.get_pending_order(client) and not db.get_setting(f"active_order:{client}")):
                text = dialogue.way_answer(text)
        if not from_staff and not db.is_paused(client) and STUCK_RE.search(text or "") \
                and len(db.history(client, 6)) >= 4 and not _irritated_answer(text):   # недоволен ботом посреди разговора
            _to_human(client, text)
            return
        if not from_staff and not db.is_paused(client) and not brain.CALL_BEFORE.search(text) and (CALLBACK_RE.search(text or "") or (HUMAN_REQ_RE.search(text or "")
                and not dialogue.refuses_staff(text)
                and not re.search(r"\bдля\b|букет|цвет|роз|подар", text or "", re.I))):   # «букет для менеджера» — не то
            _to_human(client, text)
            return
        if not from_staff and not db.is_paused(client) and _is_complaint(text):
            _complaint(client, text)
            return
        # Клиент прислал фото и теперь пишет, что хочет («у вас есть такой?») — фото с вопросом флористу.
        if not from_staff and not db.is_paused(client) and _photo_buf(client).get("photos"):
            old = _photo_timers.pop(client, None)
            if old:
                old.cancel()
            buf = _photo_buf(client)
            db.add_message(client, "user", text)
            buf.setdefault("texts", []).append(text)
            _photo_question(client, buf)
            return
        if not from_staff and db.is_paused(client):
            db.add_message(client, "user", text)
            if _replacement_choice(client, text):
                return
            # Бот молчит (клиента ведёт сотрудник), но вопрос о заказе/доставке не должен потеряться — флористу.
            if _complaint_open(client):
                telegram_bot.notify_staff_wait(client, f"😡 К жалобе клиент добавил ({_label(client)}):\n«{text}»")
            elif STATUS_RE.search(text or ""):
                telegram_bot.notify_staff_wait(client, f"{_staff_order_question(client, text)}\n{_label(client)}\n"
                                                  "Ответьте клиенту в чате или ответом на это сообщение.")
            if client.startswith("tg:"):
                # В режиме проверки «клиент» — сам сотрудник: подсказываем, почему бот молчит
                telegram_bot.send(client.split(":", 1)[1],
                                  "⏸ Бот сейчас молчит с этим клиентом: разговор передан сотруднику.\n"
                                  "/resume — снова включить бота, /reset — начать проверку заново.")
            return
        try:
            guard = _active_order_guard(client, text) if not from_staff else False
            if guard is True:
                return
            if isinstance(guard, str):
                text = guard                         # «2 — новый заказ»: обрабатываем первую фразу клиента
            if not from_staff and not quote and db.get_setting(f"replacement:{client}") and _replacement_choice(client, text):
                return
            if not from_staff and (_compare_photos(client,text) or _zoom_photo(client,text,quote)):
                return
            city_turn = not from_staff and brain.CITY_QUESTION.search(brain._last_bot_text(client, ""))
            before = {key: db.get_setting(f"{key}:{client}") or "" for key in ("shown", "seen")}
            if city_turn:
                before["shown"] = ""
            accepted = _confirm_summary(client, text, shown) if not from_staff and (not quote or quote == shown or quote == db.get_setting(f"summary_display:{client}")) else None
            stale_summary = (not from_staff and quote and "Всё верно?" in quote and
                             quote not in (shown, db.get_setting(f"summary_display:{client}")) and
                             db.get_pending_order(client) and
                             _summary_yes(text))
            retry_photo = (not from_staff and not quote and not db.get_setting(f"cardstep:{client}")
                           and re.fullmatch(r"\s*\?+\s*",text)
                           and db.get_setting(f"photo_retry:{client}")
                           and brain._last_bot_text(client,"").startswith(("Часть фото не загрузилась", "Не удалось отправить фотографии")))
            reply = (brain.respond(client, "Повторить итог") if stale_summary
                     else accepted or (not from_staff and not quote and po.current(client)
                                       and photo_flow.summary(client, text))
                     or (not from_staff and not quote and _resume_album(client, text))
                     or (not from_staff and not quote and _correct_selection(client,text))
                     or brain.respond(client, "Повторить" if retry_photo else text, from_staff=from_staff, quote=quote))
            if reply.photos and not from_staff and (retry_photo or re.search(r"\bгде\s+(?:же\s+)?фото",text,re.I)):
                links = _section_links(reply.city or db.get_city(client),[it["code"] for it in reply.photos])
                reply.text = "Отправляю фотографии ещё раз 🌸" + ("\nПосмотреть на сайте\n" + "\n".join(links) if links else "")
                if db.get_setting(f"roses:{client}") == "роза":
                    reply.text += "\nНапишите номер фото и количество роз."
                db.add_message(client,"assistant",reply.text)
            if (not from_staff and not reply.order and not reply.photos and not reply.handoff
                    and not reply.question and not reply.staff_note and db.get_city(client)
                    and db.get_setting(f"roses:{client}") == "роза"
                    and (_PHOTO_PROMISE.search(reply.text or "") or re.search(
                        r"\b(?:покажу|могу показать|показать вам|пришлю фото|скину фото)\b", reply.text or "", re.I))
                    and not re.search(r"букет|открытк|корзин|коробк|без фото|не надо", text, re.I)):
                reply = brain._rose_menu(client, db.get_city(client), text, False, promised=True) or reply
            if (not from_staff and not reply.order and not reply.photos and not reply.handoff
                    and not reply.question and _PHOTO_PROMISE.search(reply.text or "")):
                reply.text = "Не нашла подходящих фотографий. Уточнить варианты у флориста?"
                db.add_message(client, "assistant", reply.text)
            if not reply.photos and not reply.order and not from_staff and not db.get_setting(f"chosen:{client}"):
                for key, old in before.items():
                    if db.get_setting(f"{key}:{client}") and db.get_setting(f"{key}:{client}") != old:
                        db.set_setting(f"{key}:{client}", old)
            # Бот не должен молчать и не должен слать голое «Всё верно?» без самого итога (тайный покупатель):
            # вместо этого — следующий недостающий вопрос оформления.
            if not from_staff and reply and not reply.order and not reply.photos and not reply.staff_note \
                    and not reply.question and not reply.handoff and not db.is_paused(client) \
                    and (re.fullmatch(r"\W*(?:вс[её]\s+верно\??[^\n]{0,60})?\W*", reply.text or "", re.I)
                         or not re.search(r"[А-Яа-яЁёA-Za-z]", reply.text or "")                 # один «🎁»
                         or re.match(r"\W*(?:если\s+да|если\s+нет|например)\b", reply.text or "", re.I)):
                um = [m["content"] for m in db.history(client, 60) if m["role"] == "user"]
                nq = brain._next_question(um, db.get_city(client), brain._known_order(client))
                if nq:
                    db.set_setting(f"lastq:{client}", nq)
                    db.add_message(client, "assistant", nq)
                    reply.text = nq
            # Form 11: for an accepted photo quote, never request permission to show the total.
            active = po.current(client) if not from_staff else None
            if (active and active["phase"] == "accepted" and reply and not reply.order
                    and not (reply.photos or reply.question or reply.handoff or reply.staff_note)
                    and not db.is_paused(client) and photo_flow.PRE_SUMMARY.search(reply.text or "")):
                known, prompt = photo_flow.checkout(active)
                if prompt:
                    reply.text = prompt
                    db.add_message(client, "assistant", prompt)
                    db.set_setting(f"lastq:{client}", "Всё верно?" if known else prompt)
            # «Почти всё — напишите да» → «да» → снова «Почти всё»: итог не собирается — не мучаем клиента по кругу,
            # передаём флористу всё, что собрали (она оформит сама).
            if not from_staff and reply and not reply.order and brain.ALMOST_DONE_Q in (reply.text or "") \
                    and brain.CONFIRM_YES_RE.search(text or ""):
                prev_a = [m["content"] for m in db.history(client, 6) if m["role"] == "assistant"]
                if len(prev_a) >= 2 and brain.ALMOST_DONE_Q in prev_a[-2]:
                    _to_human(client, f"(бот не смог собрать итог заказа — оформите, пожалуйста, по переписке) {text}",
                              saved=True)
                    return
            # Клиент поправляет итог («адрес не тот…»), а бот присылает ТОТ ЖЕ итог — не повторяем, уточняем (тайный покупатель).
            if not from_staff and not stale_summary and reply and reply.text and not reply.order and "Всё верно?" in reply.text \
                    and not brain.CONFIRM_YES_RE.fullmatch((text or "").strip(" .!")):
                _n = lambda x: re.sub(r"\W+", "", (x or "").lower())
                prev = next((m["content"] for m in reversed(db.history(client, 6)[:-1]) if m["role"] == "assistant"), "")
                if _n(prev) == _n(reply.text):
                    city = db.get_city(client)
                    pickup = "Самовывоз" in reply.text
                    if pickup and brain._has_address([text]):
                        shops = "\n".join(f"• {brain._shop_full(a)} ({h})" for a, h in brain._pickup_shops(city))
                        nq = ("Самовывоз — только из наших магазинов 🌸\n" + shops +
                              "\n\nЗаберёте из магазина (напишите, из какого) или оформить доставку на ваш адрес?")
                    else:
                        nq = "Поняла, что-то не так 🙏 Напишите, пожалуйста, что именно исправить — и я пришлю новый итог 🌸"
                    db.add_message(client, "assistant", nq)
                    reply.text = nq
            if (not from_staff and reply and reply.text and not reply.order and not reply.photos
                    and reply.text != photo_flow.RECHECK_WAIT and _bot_stuck(client, reply.text)):
                _to_human(client, f"(бот не понимает клиента — повторяет одно и то же) {text}", saved=True)
                return
        except llm.BudgetExceeded as e:
            # Дневной лимит денег на ИИ исчерпан — к ИИ не обращаемся, клиента ведёт флорист (Абдулла 17.11).
            log.warning("Лимит ИИ: %s", e)
            if not from_staff:
                _to_human(client, f"(у бота закончился дневной лимит на ИИ — ответьте клиенту сами) {text}", saved=True)
            return
        except Exception as exc:
            log.exception("Ошибка ответа для %s", client)
            _send_text(client, "Последние данные не сохранились. Повторите, пожалуйста, последний шаг 🌸"
                       if isinstance(exc, brain.DraftWriteError) else SORRY)
            telegram_bot.notify_staff(client, f"⚠️ Бот не смог ответить ({_label(client)}).\n"
                                              f"Сообщение клиента: {text}\nОтветьте на это сообщение, чтобы написать клиенту.")
            return

        active = po.current(client)
        if active and (reply.order or "Всё верно?" in (reply.text or "")):
            if reply.order and active.get("recheck"):
                # Never save an order or treat an unshown total as confirmed.
                active["recheck_final"] = True
                po.save(active)
                if shown and db.get_pending_order(client) and brain._order_summary(db.get_pending_order(client)) == shown:
                    db.set_setting(f"summary_sent:{client}", shown)
                photo_flow.say(client, photo_flow.RECHECK_WAIT, _send_text)
                return
            if active["phase"] != "accepted" or not active["price"]:
                db.clear_pending_order(client)
                photo_flow.say(client, photo_flow.next_step(active), _send_text)
                po.save(active)
                return
            if reply.order:
                brain._apply_client_state(reply.order, client, db.get_city(client))
                if not accepted or brain._order_summary(reply.order) != shown:
                    db.set_pending_order(client, reply.order)
                    reply = brain.Reply(text=brain._order_summary(reply.order), city=db.get_city(client))
                elif active.get("before") and not active.get("approved"):
                    db.set_setting("summary_sent:" + client, shown)
                    photo_flow.say(client, "Сначала дождёмся согласования состава с флористом 🌸", _send_text)
                    return
        if reply.order:
            # Не сбрасывать заказ и не обещать отправку до проверки всех обязательных полей.
            users = "\n".join(m["content"] for m in db.history(client, 1000) if m["role"] == "user")
            missing = brain._order_missing(reply.order, users, None if from_staff else client)
            ready = _order_ready(reply.order)
            if missing or not ready or not accepted:
                if missing:
                    prompt = missing
                elif not ready:
                    prompt = "Уточните, пожалуйста, состав заказа и данные для получения 🌸"
                else:
                    db.set_pending_order(client, reply.order)
                    prompt = brain._order_summary(reply.order)
                db.set_setting(f"lastq:{client}", prompt)
                db.add_message(client, "assistant", prompt)
                reply = brain.Reply(text=prompt, city=reply.city)
        if reply.order:
            reply.order["_call_before"] = bool(db.get_setting(f"call_before:{client}"))
            if db.get_setting(f"chat_only:{client}"):
                reply.order["_chat_only"] = True
            reply.order["_closed_buds"] = bool(db.get_setting(f"closed_buds:{client}"))
        order_id = db.save_order(client, reply.order) if reply.order else None
        if order_id:
            if active:
                po.invalidate(client)
            brain._remember_sent_items(reply.order, client)
            db.clear_pending_order(client)
            brain._clear_client_state(client)
            brain.start_new_order(client)          # следующий заказ — с нуля (без «доставка/завтра» прошлого)
            db.set_setting(f"active_order:{client}", order_id)   # ТЗ п.11: активен, пока не нажмут «Заказ доставлен»
        if reply.order:
            # Фото заказанных товаров — чтобы флорист сразу видел, что собирать.
            order_city = db.get_city(client) or reply.city
            items = []
            for it in reply.order.get("товары", []):
                code = (it.get("код") or "").strip().lower()
                obj = catalog.get(code, order_city) if code else brain._find_by_title(str(it.get("название") or ""), order_city)
                if obj and obj.get("images"):
                    items.append(obj)
            card = _format_order(order_id, client, reply)
            db.set_setting(f"ostatus:{order_id}", "check")
            db.set_setting(f"oawait:{order_id}", client)      # пока флорист реально не напишет клиенту
            db.set_setting(f"ocheck:{client}", order_id)
            telegram_bot.notify_staff_order(client, items, card, buttons=_check_buttons(order_id), order_id=order_id)
            telegram_bot.ring(order_id, lambda oid=order_id: db.get_setting(f"ostatus:{oid}") == "check", client,
                              quiet=brain.shops_closed_now(db.get_city(client)))
            if order_city in catalog.city_names:
                try:
                    db.set_setting(f"cardshop:{order_id}", order_city)
                except Exception:
                    log.warning("Не удалось сохранить магазин карточки %s", order_id)
        elif reply.order_raw:
            log.warning("Заказ не распознан (%s): %s", client, reply.order_raw)
        if order_id and reply.text:
            reply.text += f"\nНомер заказа: №{db.order_no(order_id)} (на {db.order_day(order_id)})"   # по нему клиент может спросить или отменить
        if not from_staff and (reply.question or reply.handoff):
            try:
                sent_staff = _ask_staff(client, reply, text)
            except Exception as exc:
                log.warning("Не удалось подтвердить отправку вопроса: %s", type(exc).__name__)
                sent_staff = False
            if not sent_staff and not reply.order and not db.is_paused(client):
                reply.text = _RETRY_STAFF
                db.add_message(client, "assistant", reply.text)
        if reply.text and not from_staff and re.search(r"шалом|shalom", text or "", re.I) \
                and not re.search(r"шалом", reply.text, re.I):
            reply.text = re.sub(r"^\s*здравствуйте!?\s*(?:🌸\s*)?", "", reply.text, count=1, flags=re.I)
            reply.text = f"Шалом! 🤝\n{reply.text}"
        elif reply.text and not from_staff and SALAM_RE.search(text or "") and not re.search(r"алейкум", reply.text, re.I):
            # «Салам алейкум» — отвечаем тем же, с улыбкой, и продолжаем как обычно.
            greet = "Ва алейкум ассалам! 🤝 Мир вашему дому — а цветы мы принесём 😊"
            if re.match(r"\s*здравствуйте!?", reply.text, re.I):
                reply.text = re.sub(r"^\s*здравствуйте!?\s*(?:🌸\s*)?", greet + " ", reply.text, count=1, flags=re.I)
            else:
                reply.text = f"Ва алейкум ассалам! 🤝\n{reply.text}"
        if reply.text:
            # ТЗ п.9: служебные пометки в квадратных скобках («[уточнить]») клиенту никогда не показываем.
            reply.text = re.sub(r"[ \t]*\[[^\]\n]{0,60}\][ \t]*", " ", reply.text).replace(" ,", ",").strip()
        album = len(reply.photos) >= 2 and not client.startswith("ig:") and not reply.order
        media_sent = False
        if reply.photos and not client.startswith("ig:") and not reply.order:
            if album and not from_staff and not db.get_setting(f"chosen:{client}") and not db.get_setting(f"cardstep:{client}"):
                # До подтверждения отправки номера из новой подборки выбирать нельзя.
                db.set_setting(f"photo_retry:{client}", ",".join(it["code"] for it in reply.photos))
                for key in ("shown", "seen"):
                    db.set_setting(f"{key}:{client}", before[key])
            if city_turn and reply.city and not brain._is_piece_rose(reply.photos[0], reply.city):
                try:
                    _send_text(client, f"{brain._client_town(client, reply.city)} 🌸 Подбираю варианты.")
                except Exception as exc:
                    log.warning("Подтверждение города: %s", type(exc).__name__)
            sent = _send_selection(client, reply.photos, before)
            media_sent = True
            if len(sent) < len(reply.photos):
                notice = _photo_problem(client, bool(sent))
                reply.text = (reply.text + "\n\n" + notice if reply.avail_item and reply.text else notice)
                album = False
        if reply.text and album:
            # Несколько букетов — это ПРИМЕРЫ работ: наличие цветов флорист уточнит после выбора (Абдулла).
            reply.text = re.sub(r"Ответьте\s+«этот»\s+на\s+фото\.?", "Напишите номер фото (1, 2, 3…) или ответьте на фото.",
                                reply.text)
            if not db.get_setting(f"availnote:{client}") and not re.search(r"за 1 шт|готовые букеты из|ближайшие по количеству|Осталось выбрать вариант|Вот букеты — ", reply.text):   # поштучно / «N роз» — не «примеры работ»
                reply.text = reply.text.rstrip() + "\n\n" + AVAIL_NOTE
                db.set_setting(f"availnote:{client}", "1")
        sent_text = False
        if reply.text:
            pending = db.get_pending_order(client) if not from_staff and not reply.order else None
            summary = brain._order_summary(pending) if pending else ""
            original = reply.text
            for q in (brain.ALMOST_DONE_Q,):                # один и тот же вопрос дважды в ответе — оставляем один
                while reply.text.count(q) > 1:
                    i = reply.text.rfind(q)
                    reply.text = (reply.text[:i] + reply.text[i + len(q):]).strip()
            # Одно и то же предложение два раза подряд («Скидок нет 🌸 Скидок нет 🌸») — оставляем одно.
            reply.text = re.sub(r"([^.!?\n]{12,}?[.!?]?\s*(?:🌸)?)\s*\1", r"\1", reply.text)
            paras = [p for p in reply.text.split("\n\n")]
            reply.text = "\n\n".join(p for i, p in enumerate(paras) if p.strip() and p not in paras[:i])
            if summary and original.endswith(summary):
                try:
                    marked = _mark_revision(db.get_setting(f"summary_previous:{client}"), summary)
                    displayed = original[:-len(summary)] + marked
                    sent_summary = _send_text(client, displayed)
                except Exception as exc:
                    log.warning("Не удалось отправить итог: %s", type(exc).__name__)
                    sent_summary = False
                if sent_summary:
                    db.set_setting(f"summary_sent:{client}", summary)
                    db.set_setting(f"summary_display:{client}", displayed)
                    db.set_setting(f"summary_previous:{client}", summary)
                    db.set_setting(f"lastq:{client}", "Всё верно?")
                else:
                    _send_text(client, "Не удалось отправить итог. Напишите «повторить итог» 🌸")
            else:
                outgoing = brain.pretty(reply.text)
                if (media_sent and sent and not from_staff and not db.get_setting(f"cardstep:{client}")
                        and not all(catalog.is_addon(it, reply.city or db.get_city(client)) for it in reply.photos)):
                    if album and not any(catalog.is_addon(it, reply.city or db.get_city(client)) for it in reply.photos):
                        outgoing = _album_prices(client, reply.photos, sent, outgoing)
                    outgoing = _catalog_footer(outgoing, reply.city or db.get_city(client))
                sent_text = _send_text(client, outgoing)
                if from_staff and sent_text and question_id:
                    telegram_bot.finish_question(client, question_id, "text", staff_name)
        if album:
            if (sent_text and not from_staff and sent == [it["code"] for it in reply.photos]
                    and not any(catalog.is_addon(it, reply.city or db.get_city(client))
                                or brain._is_piece_rose(it, reply.city or db.get_city(client))
                                for it in reply.photos)):
                _schedule_hint(client, ",".join(sent), turn)
        elif not media_sent:
            for item in reply.photos:
                _send_photo(client, item)

        if reply.avail_item and not from_staff:   # выбрал букет из каталога — флорист сразу проверяет наличие
            it = reply.avail_item
            photo = images.public_url(it) if config.PUBLIC_BASE_URL else (it.get("images") or [None])[0]
            _avail_request(client, photo,
                           f"🔎 Клиент выбрал: {it['title']} — {it['price']} ₽\n"
                           + ("☎️ Позвонить перед выездом\n" if db.get_setting(f"call_before:{client}") else "")
                           + ("🌹 Пожелание клиента — только закрытые бутоны\n" if db.get_setting(f"closed_buds:{client}") else "")
                           + (f"‼️ {reply.avail_note}\n" if reply.avail_note else "")
                           + "Проверьте наличие (бот пока собирает данные)",
                           {"item": it["code"], "title": it["title"], "card": False, "q": "есть в наличии?", "n": 0})
        if from_staff:
            return bool(sent_text)
        if reply.staff_note:                     # дополнение к отправленному заказу, отмена и т.п.
            telegram_bot.notify_staff_order(client, reply.staff_photos, f"{reply.staff_note}\n{_label(client)}")


# ---------- Проверка наличия флористом (кнопки под заявкой) ----------

CHECK_ACTIONS = {
    "ok": ("✅ Всё верно", "Всё в наличии, заказ подтверждён 🌸 Флорист напишет вам в ближайшие минуты ⏱ — "
                          "уточнит детали и пришлёт оплату."),
    "no": ("❌ Что-то не в наличии", "Кое-чего из заказа сейчас нет 🙏 Флорист напишет вам в ближайшие минуты ⏱ "
                                    "и предложит замену."),
    "other": ("✍️ Другое — отвечу сам", "Флорист напишет вам в ближайшие минуты ⏱ 🌸"),
}


def _check_buttons(order_id, actions=("ok", "no", "other")):
    return [[{"text": CHECK_ACTIONS[a][0], "callback_data": f"chk:{a}:{order_id}"}] for a in actions]


def on_more(client):
    """Кнопка «💐 Ещё варианты клиенту»: отправляем клиенту 5 букетов, которых он ещё не видел (его город,
    по его запросу). Флористу не нужно идти на сайт. Возвращает текст для флориста."""
    city = db.get_city(client) or next(iter(catalog.city_names), None)
    cc = catalog.get_city(city) if city else None
    if not cc:
        return "Каталог города не загружен — попробуйте позже."
    seen = set()
    for k in ("shown", "seen"):
        seen |= {c for c in (db.get_setting(f"{k}:{client}") or "").split(",") if c}
    query = brain._catalog_query(db.history(client, 60)) or "популярные букеты"
    roses = db.get_setting(f"roses:{client}") == "роза" and not db.get_setting(f"chosen:{client}")
    token = selection_month.set(brain.order_month(client))
    try:
        if roses:
            qty = int(db.get_setting(f"roseqty:{client}") or 0)
            limit = int(db.get_setting(f"rose_limit:{client}") or 0)
            items = brain._mixed_prices(brain._ready_roses([it for it in _rose_items(city) if it["code"] not in seen
                        and (it.get("stock") is None or it["stock"] >= qty)
                        and (not limit or it["price"] * max(qty,1) <= limit)]), limit=5)
        else:
            net = int(db.get_setting(f"net_limit:{client}") or 0)
            items = [it for it in cc.relevant_items(query, limit=90, bouquets_only=True)
                     if it["code"] not in seen and (not net or it["price"]<=net)][:5]
        if not roses and not items and not net and not brain.catalog_budget(query):
            items = [it for it in cc.relevant_items("популярные букеты", limit=60, bouquets_only=True)
                     if it["code"] not in seen][:5]
    finally:
        selection_month.reset(token)
    if not items:
        return "Новых вариантов не нашлось — клиенту уже показали всё подходящее."
    with _client_locks[client]:
        text = ("Вот ещё сорта роз 🌹 Цена за 1 шт. Напишите номер фото и количество." if roses else
                "Вот ещё варианты от флориста 🌸 Какой нравится? Ответьте «этот» на фото.")
        if not client.startswith("ig:"):
            before = {k: db.get_setting(f"{k}:{client}") or "" for k in ("shown", "seen")}
            sent = _send_selection(client, items, before)
            if len(sent) != len(items):
                _send_text(client, _photo_problem(client, bool(sent)))
                return f"Telegram подтвердил {len(sent)} из {len(items)} фотографий."
        else:
            for it in items:
                _send_photo(client, it)
            db.set_setting(f"shown:{client}", ",".join(it["code"] for it in items))
            db.set_setting(f"seen:{client}", ",".join((list(seen) + [it["code"] for it in items])[-200:]))
        _send_text(client, _catalog_footer(text,city))
        db.add_message(client, "assistant", text)
    return f"Отправила клиенту {len(items)} новых вариантов 💐"


QUESTION_ACTIONS = {"yes": "✅ Да", "no": "❌ Нет", "other": "✍️ Другое — отвечу сам"}


def on_question(qid, action, staff_name=""):
    """Флорист нажал кнопку под вопросом бота. Передаём ответ клиенту. Возвращает текст для флориста."""
    try:
        data = json.loads(db.get_setting(f"q:{qid}") or "{}")
    except ValueError:
        data = {}
    client, q = data.get("client"), (data.get("q") or "").strip()
    if not client or action not in QUESTION_ACTIONS:
        return "Вопрос не найден."
    with _client_locks[client]:
        if db.get_setting(f"q_done:{qid}"):
            return "На этот вопрос уже ответили."
        if not _current_question(client, qid):
            return "Этот вопрос уже закрыт или устарел. Проверьте переписку."
        if action == "other":
            return "Напишите свой ответ клиенту через «Ответить» на этом сообщении."
        # Клиенту — только сам ответ, без пересказа служебного вопроса.
        fresh = bool(re.search(r"свеж", q, re.I))
        if action == "yes":
            text = ("Флорист проверила: букет свежий и есть в наличии 🌸" if fresh else "Флорист ответила: да, можно 🌸")
        else:
            text = ("К сожалению, этот букет сейчас не свежий 🙏 Давайте подберём другой вариант." if fresh
                    else "К сожалению, нет 🙏 Давайте подберём другой вариант.")
        try:
            sent = _send_text(client, text)
        except Exception:
            sent = False
        if not sent:
            return "Нет подтверждения отправки. Проверьте чат перед повтором."
        telegram_bot.finish_question(client, qid, action, staff_name)
        db.add_message(client, "assistant", text)
        return f"{QUESTION_ACTIONS[action]} — клиенту отправлено."


def _confirmed_delivery(o):
    if o.get("получение") != "доставка":
        return ""
    amount = o.get("доставка_цена")
    quote = o.get("_расчёт_доставки")
    if isinstance(quote, dict):
        def normalized(value):
            return " ".join(re.findall(r"\w+", str(value or "").casefold()))
        route = normalized(quote.get("route"))
        address = normalized(o.get("адрес"))
        city = normalized(o.get("город"))
        if not address or normalized(quote.get("city")) != city or route not in (address, city + " " + address):
            return ""
        amount = quote.get("amount")
    if not re.fullmatch(r"[0-9]+", str(amount)):
        return ""
    return "Доставка — " + (brain._rub(amount) if int(amount) else "бесплатно")


def _album_prices(client, items, sent, text):
    history = (db.get_setting(f"album_all:{client}") or "").split(",")
    if (not sent or history[-len(sent):] != sent or "Стоимость букетов" in text
            or sent != [it["code"] for it in items]
            or any(it.get("sizes") or it.get("rose_count") or type(it.get("price")) is not int
                   or it["price"] <= 0 for it in items)):
        return text
    start = len(history) - len(sent) + 1
    prices = "\n".join(f"{n} — {brain._rub(it['price'])}" for n, it in enumerate(items, start))
    return f"Стоимость букетов 🌸\n\n{prices}\n\n{text}"


def _catalog_footer(text, city):
    base = (config.cities().get(city) or "").rstrip("/")
    if not base or base in text:
        return text
    return text.rstrip() + f"\n\nЕщё больше букетов на сайте 🌸\n{base}"


def _features(item):
    text = (item["title"] + " " + (item.get("description") or "")).lower()
    flowers = {name for name, pat in brain.FLOWERS.items() if pat.search(text)}
    colors = set(re.findall(r"\b(?:бел|красн|розов|кремов|ж[её]лт|фиолетов|бордов|нежн|ярк|персиков)", text))
    style = set(re.findall(r"\b(?:букет|композиц|коробк|корзин|конверт|шляпн|моно)", text))
    return flowers, colors, style


def _replacement_rank(original):
    flowers, colors, style = _features(original)
    def score(it):
        f, c, s = _features(it)
        difference = abs(it["price"] - original["price"]) / original["price"]
        similarity = (len(f & flowers) / max(1, len(f | flowers))
                      + 0.6 * bool(c & colors) + 0.8 * bool(s & style))
        return (int(difference / 0.25), -similarity, difference)
    return score


def _offer_replacements(client, codes, oid=None, *, unavailable=()):
    """Показываем только альтернативы. Состав заявки меняет флорист после согласования."""
    key = f"replacement:{client}"
    db.del_setting(key)
    city = db.get_city(client)
    cc = catalog.get_city(city)
    if not cc or not client.startswith(("tg:", "tgb:")) or db.get_setting(f"neworder:{client}"):
        return ""
    active = db.get_setting(f"active_order:{client}")
    if oid and active and str(oid) != str(active):
        return ""
    original = [cc.by_code[c] for c in codes if c in cc.by_code]
    piece = any(brain._is_piece_rose(it, city) for it in original)
    sections = {SOURCES[5][0]} if piece else {s[0] for s in SOURCES[1:4]}
    base = original[0].get("price") if len(original) == 1 else None
    seen = {it["images"][0] for it in original if it.get("images")}
    order = db.get_order(oid) if oid else None
    month = brain.order_month(client, date=(order[1].get("дата") if order else None))
    options = []
    for section, items in cc.sections:
        if section not in sections:
            continue
        for it in items:
            if (it["code"] in codes or it["code"] in unavailable or not it.get("images") or it["images"][0] in seen
                    or not it.get("price") or (it.get("stock") is not None and it["stock"] <= 0)
                    or not in_season(it, month) or (piece and not brain._is_piece_rose(it, city))):
                continue
            seen.add(it["images"][0])
            options.append(it)
    if base:
        options.sort(key=_replacement_rank(original[0]))
    if not options:
        return ""
    try:
        sent = _send_album(client, options[:10])
    except Exception:
        logging.exception("Не удалось показать замены")
        return ""
    if not sent:
        return ""
    start = len(db.get_setting(f"album_all:{client}").split(",")) - len(sent) + 1
    choices = {}
    for n, code in enumerate(sent, start):
        it = next(x for x in options if x["code"] == code)
        line = f"№{n} · {it['title']} — {brain._rub(it['price'])}" + (" за шт." if piece else "")
        if base:
            delta = it["price"] - base
            line += (" (та же цена)" if not delta else
                     f" ({'дороже' if delta > 0 else 'дешевле'} на {brain._rub(abs(delta))})")
        choices[str(n)] = line
    draft_codes = {}
    if not (oid or active or piece or db.is_paused(client) or db.get_setting(f"cardstep:{client}")):
        draft_codes = dict(zip(choices, sent))
    db.set_setting(key, json.dumps(dict(choices=choices, draft_codes=draft_codes, unavailable=sorted(set(unavailable) | set(codes) - {None}),
                                         oid=oid, active=active, city=city,
                                         until=time.time() + config.HUMAN_PAUSE_HOURS * 3600)))
    return _catalog_footer("Часть цветов недоступна 🌸 Вот варианты замены из каталога.\n"
            + "\n".join(choices.values()) + "\nНапишите номер фото. Флорист проверит наличие выбранного варианта.", city)


def _replacement_choice(client, text):
    key = f"replacement:{client}"
    raw = db.get_setting(key)
    if not raw:
        return False
    data = json.loads(raw)
    if (time.time() >= data["until"] or db.get_city(client) != data["city"]
            or db.get_setting(f"active_order:{client}") != data["active"]
            or db.get_setting(f"neworder:{client}")):
        db.del_setting(key)
        return False
    match = re.fullmatch(r"\s*(?:фото\s*)?№?\s*(\d{1,3})\s*", text or "", re.I)
    choice = data["choices"].get(match[1]) if match else None
    if not choice:
        return False
    if not db.is_paused(client):
        code = data.get("draft_codes", {}).get(match[1])
        item = catalog.get(code, data["city"]) if code else None
        if not item or db.get_setting(f"chosen:{client}") or db.get_setting(f"ocheck:{client}"):
            return False
        db.add_message(client, "user", text)
        photo = images.public_url(item) if config.PUBLIC_BASE_URL else item["images"][0]
        qid = _avail_request(client, photo, f"Замена · {choice}\nПроверяем наличие, пока клиент оформляет заказ.",
                             {"item": code, "title": item["title"], "replacement": True,
                              "unavailable": data.get("unavailable", [])})
        if not qid:
            reply = "Пока не удалось передать выбор флористу. Пожалуйста, повторите номер фото 🌸"
        else:
            db.del_setting(key)
            db.clear_pending_order(client)
            db.del_setting(f"upsize:{client}")
            db.set_setting(f"chosen:{client}", code)
            db.set_setting(f"availq:{client}", code)
            db.set_setting(f"replacement_check:{client}", str(qid))
            users = [m["content"] for m in db.history(client, 1000) if m["role"] == "user"]
            question = (brain._continue_known_way(client, data["city"]) or
                        brain._next_question(users, data["city"], brain._known_order(client)))
            if question.startswith("Открытку добавим?"):
                question = brain.CARD_ASK_Q.format(min=min((c["price"] for c in catalog.cards(data["city"])), default=50))
            db.set_setting(f"lastq:{client}", question)
            reply = f"Передала флористу вариант №{match[1]} на проверку 🌸\n\n{question}"
        _send_text(client, reply)
        db.add_message(client, "assistant", reply)
        return True
    ref = f"Заявка №{db.order_no(data['oid'])}" if data["oid"] else "Замена по фото"
    if telegram_bot.notify_staff_wait(client, f"{ref} · Клиент выбрал замену {choice}\nПроверьте наличие и ответьте клиенту."):
        db.del_setting(key)
        reply = "Передала ваш выбор флористу 🌸 Дождитесь подтверждения наличия."
    else:
        reply = "Пока не удалось передать выбор флористу. Пожалуйста, повторите номер фото 🌸"
    _send_text(client, reply)
    db.add_message(client, "assistant", reply)
    return True


def on_check(order_id, action):
    """Флорист нажал кнопку под заявкой. Сообщаем клиенту результат проверки. Возвращает текст для флориста."""
    action = {"swap": "no"}.get(action, action)        # старые заявки с кнопкой «Нужна замена»
    row = db.get_order(order_id)
    if not row or action not in CHECK_ACTIONS:
        return "Заявка не найдена."
    client, _ = row
    if db.get_setting(f"ostatus:{order_id}") != "check":
        return f"По заявке №{db.order_no(order_id)} уже отмечено, повторно не отправляю."
    label, text = CHECK_ACTIONS[action]
    if action == "ok":
        text += f"\n\nЗаявка №{db.order_no(order_id)} на {db.order_day(order_id)}"
        cost = _confirmed_delivery(row[1] or {})
        if cost:
            text += "\n" + cost
    with _client_locks[client]:
        if db.get_setting(f"ostatus:{order_id}") != "check":
            return "По заявке уже ответили."
        offer = ""
        if action == "no":
            codes = {str(it.get("код") or "").strip().lower() for it in row[1].get("товары", [])}
            if re.search(r"\b(?:не заменя\w*|не менять|нельзя (?:замен\w*|менять)|без замен\w*)\b",
                         str(row[1].get("комментарий") or ""), re.I):
                text = "Часть цветов недоступна. Флорист свяжется с вами, чтобы уточнить заказ 🌸"
            else:
                offer = _offer_replacements(client, codes, order_id)
                text = offer or text
        _send_text(client, text)
        db.add_message(client, "assistant", text)
        db.set_setting(f"ostatus:{order_id}", action)
        db.del_setting(f"ocheck:{client}")
        db.del_setting(f"waitnote:{client}")
        if action in ("no", "other"):
            db.pause(client, config.HUMAN_PAUSE_HOURS)    # дальше с клиентом говорит флорист, бот не мешает
    if action == "ok":
        # Кнопка «💳 Оплата» (QR Точки, on_pay) готова, но пока отключена — Абдулла: «пока отбой».
        # Нажатие кнопки — это ответ БОТА. Флорист должна сама написать клиенту (оплата, детали) — до этого
        # заявка висит в «📭 Без ответа», а здесь — кнопка «✅ Ответил(а)».
        telegram_bot.notify_staff_wait(client, f"✅ Заявка №{db.order_no(order_id)}: клиенту написали «всё в наличии, "
                                               "флорист напишет в ближайшие минуты».\n"
                                               "👉 Напишите клиенту сами: детали и оплата.")
    elif offer:
        telegram_bot.notify_staff_wait(client, f"Заявка №{db.order_no(order_id)} · Показаны варианты замены.",
                                       stock_reminder=True)
    elif action == "other":
        telegram_bot.notify_staff_wait(client, f"✍️ Заявка №{db.order_no(order_id)}: клиенту написали, что вы скоро ответите.\n"
                                          "Напишите клиенту сами (в чате или ответом на это сообщение). "
                                          f"Бот молчит с ним {config.HUMAN_PAUSE_HOURS:g} ч; "
                                          "/resume ответом на это сообщение — включить бота.")
    else:
        telegram_bot.notify_staff_wait(client, f"❌ Заявка №{db.order_no(order_id)} · Часть цветов недоступна.",
                                       stock_reminder=True)
    name = telegram_bot.client_name(client)
    return f"№{db.order_no(order_id)}{f' ({name})' if name else ''}: {label} — клиенту отправлено."


# ---------- Кнопки внизу у сотрудников: «📭 Без ответа», «📋 Заказы на сегодня» — коротко, без долгой прокрутки ----------

_MSK_TZ = datetime.timezone(datetime.timedelta(hours=3))


def _order_day(o, created):
    """На какой день заказ: «сегодня/завтра» считаем от дня оформления, «02.11» — как есть."""
    d = str(o.get("дата") or "").lower()
    base = datetime.datetime.fromtimestamp(created, _MSK_TZ).date()
    for word, add in (("послезавтра", 2), ("завтра", 1), ("сегодня", 0)):
        if word in d:
            return base + datetime.timedelta(days=add)
    return brain._resolve_date(d)


def _dur(mins):
    """550 → «9 ч 10 мин», 45 → «45 мин», 120 → «2 ч»."""
    mins = max(1, int(mins))
    h, m = divmod(mins, 60)
    return f"{h} ч" + (f" {m} мин" if m else "") if h else f"{m} мин"


def _num(oid):
    """«№2» — номер среди заказов на тот же день (у каждого дня свои №1, №2…)."""
    return f"№{db.order_no(oid)}"


def _close_minutes():
    hh, mm = (int(x) for x in (config.DAY_CLOSE or "22:00").split(":"))
    return hh * 60 + mm


def _short_line(oid, client, o):
    """«№12 · 14:00 · Крайнего 90 · Иван» — одна строка на заказ."""
    when = str(o.get("время") or "").strip()
    pickup = (o.get("получение") or "").lower().startswith("самовывоз")
    where = ("самовывоз " if pickup else "") + str(o.get("адрес") or "").replace("ул. ", "")
    raw = str(o.get("заказчик") or "")
    who = "без номера заказчика" if re.search(r"сюрприз|не оставил", raw, re.I) else re.split(r"[,(]", raw)[0].strip()
    if not brain._meaningful(who) or brain._name_from(who) == "" and who != "без номера заказчика":
        who = telegram_bot.client_name(client).split(" @")[0]             # «null», «Точно» → имя из Telegram
    parts = [_num(oid), when if brain._meaningful(when) else "", where[:40], who[:20]]
    return " · ".join(p for p in parts if p and p not in ("—", "..."))


def _day_start(now=None):
    """Начало рабочего дня магазина: последнее закрытие (22:00 МСК). Заказы после закрытия — уже следующего дня."""
    now = now or time.time()
    d = datetime.datetime.fromtimestamp(now, _MSK_TZ)
    close = d.replace(hour=_close_minutes() // 60, minute=_close_minutes() % 60, second=0, microsecond=0)
    if close > d:
        close -= datetime.timedelta(days=1)
    return close.timestamp()


def _biz_today(now=None):
    """Какой день сейчас «рабочий»: после 22:00 — уже завтрашний (заказы принимаем на него)."""
    return (datetime.datetime.fromtimestamp(now or time.time(), _MSK_TZ)
            + datetime.timedelta(minutes=24 * 60 - _close_minutes())).date()


def _answered(oid):
    """Флорист РЕАЛЬНО написал клиенту после заявки (в чате или через бота). Нажатие «Всё верно» — это лишь статус."""
    return not db.get_setting(f"oawait:{oid}")


_MARKS = {"check": "⏳ ждёт проверки", "ok": "✅ подтверждён", "no": "❌ нет в наличии", "other": "✍️ флорист отвечает сам(а)"}


def _status_line(oid):
    st = db.get_setting(f"ostatus:{oid}") or ""
    who = db.get_setting(f"owho:{oid}") or ""
    line = _MARKS.get(st, "• статус неизвестен") + (f" — {who.split(' @')[0]}" if who and st != "check" else "")
    return line + ("" if _answered(oid) else " · 💬 клиенту ещё не писали")


def on_report(kind):
    now = time.time()
    rows = db.recent_orders(now - 7 * 86400)
    if kind == "human":
        rows_h = _human_waiting(now)
        photos_q = _photo_questions(now)
        if not rows_h and not photos_q:
            return "🙋 Сейчас никто не ждёт сотрудника 👍", []
        if not rows_h:
            return _photo_block(photos_q, now).strip(), []
        lines = [f"• {telegram_bot.client_name(c).split(' @')[0] or c.split(':', 1)[-1]} — ждёт {_dur(int((now - t) // 60))}"
                 + (f" · @{telegram_bot.client_name(c).split(' @')[1]}" if " @" in telegram_bot.client_name(c) else "")
                 for c, t in rows_h]
        return ("🙋 Ждут живого сотрудника (" + str(len(rows_h)) + "):\n" + "\n".join(lines)
                + "\n\nОтветьте им в чате магазина и нажмите «✅ Ответил(а)» под их сообщением."
                + _photo_block(photos_q, now)), []
    if kind == "noanswer":
        rows = [r for r in rows if r[3] >= _day_start(now)]          # только сегодняшние заявки
        left = [(oid, c, o) for oid, c, o, _t in rows if not _answered(oid)]       # по порядку номеров
        unchecked = [x for x in left if db.get_setting(f"ostatus:{x[0]}") == "check"]
        checked = [x for x in left if db.get_setting(f"ostatus:{x[0]}") != "check"]
        lines = []
        if unchecked:                                   # самое срочное — никто даже не нажал кнопку
            lines.append("⏳ Не проверены (никто не нажал кнопку):")
            lines += [f"• {_short_line(oid, c, o)}" for oid, c, o in unchecked]
        if checked:
            lines.append(("\n" if lines else "") + "💬 Проверены, но клиенту не написали:")
            lines += [f"• {_short_line(oid, c, o)}\n   {_status_line(oid).split(' · ')[0]}" for oid, c, o in checked]
        # Клиенты, которым флорист должен ответить сама (просил сотрудника, вопрос, «Другое»), а ответа ещё нет.
        # Клиенты, ждущие живого сотрудника, — отдельная кнопка «🙋 Ждут сотрудника», здесь их не дублируем.
        ids = [oid for oid, _c, _o in unchecked + checked][:24]
        return (("📭 Без ответа:\n\n" + "\n".join(lines[:40])) if lines else "📭 Всем ответили 👍"), ids
    today = _biz_today(now)
    after_close = today != datetime.datetime.now(_MSK_TZ).date()   # после 22:00 — список уже на завтра
    first = (f"📋 Магазин закрыт — заказы на завтра, {today:%d.%m}" if after_close
             else f"📋 Заказы на сегодня, {today:%d.%m}")
    out, ids = [], []
    for title, day in ((first, today), (f"📅 На {today + datetime.timedelta(days=1):%d.%m}",
                                        today + datetime.timedelta(days=1))):
        items = [(oid, c, o) for oid, c, o, created in rows if _order_day(o, created) == day]
        items.sort(key=lambda x: (datetime.datetime.strptime(db.order_day(x[0]) or "01.01", "%d.%m").timetuple().tm_yday,
                                  db.order_no(x[0])))
        if not items and day != today:
            continue
        out.append(f"{title} ({len(items)}):" if items else f"{title}: заказов нет.")
        out += [f"• {_short_line(oid, c, o)}\n   {_status_line(oid)}" for oid, c, o in items[:20]]   # по номерам
        ids += [oid for oid, _c, _o in items]
        out.append("")
    return "\n".join(out).strip(), ids[:24]


def _photo_questions(now=None):
    """Вопросы «есть такой букет?» по фото, на которые флорист ещё не нажал кнопку (за 2 дня)."""
    now = now or time.time()
    out = []
    for r in db._exec("SELECT key, value FROM settings WHERE key LIKE 'phq:%'").fetchall():
        try:
            rec = json.loads(r["value"])
        except ValueError:
            continue
        if not rec.get("done") and rec.get("ts") and rec["ts"] >= _day_start(now):   # только за этот рабочий день
            qid = r["key"].partition(":")[2]
            if qid.isdigit():
                out.append(dict(rec, qid=int(qid)))
    return sorted(out, key=lambda x: x["ts"])


def _photo_block(photos_q, now):
    if not photos_q:
        return ""
    lines = [f"• {telegram_bot.client_name(r['client']).split(' @')[0] or 'клиент'} — «{(r.get('q') or 'есть такой?')[:40]}»"
             f" · ждёт {_dur(int((now - r['ts']) // 60))}" for r in photos_q]
    return ("\n\n📸 Вопросы по фото — нажмите «Есть / Нет / Другое» под фото (" + str(len(photos_q)) + "):\n"
            + "\n".join(lines))


def _human_waiting(now=None):
    """Клиенты, которые просили живого сотрудника (или ждут ответа флориста), а им ещё не ответили."""
    now = now or time.time()
    # Только за текущий рабочий день: после закрытия (22:00) счётчик с нуля, старое — в итогах дня.
    return sorted([w for w in telegram_bot.waiting_clients() if w[1] >= _day_start(now)], key=lambda x: x[1])


def staff_counts():
    """Цифры для кнопок внизу: без ответа / заказы на сегодня / ждут сотрудника."""
    now = time.time()
    _t, noans = on_report("noanswer")
    _t2, today = on_report("today")
    return {"noanswer": len(noans),
            "today": sum(1 for oid in today if db.order_day(oid) == _biz_today(now).strftime("%d.%m")),
            "tomorrow": sum(1 for oid in today
                            if db.order_day(oid) == (_biz_today(now) + datetime.timedelta(days=1)).strftime("%d.%m")),
            "human": len(_human_waiting(now)) + len(_photo_questions(now))}


def day_summary():
    """Итоги дня: сколько заявок с открытия до закрытия и что осталось без ответа (с кнопками «№…»)."""
    now = time.time()
    start = _day_start(now - 300)                       # итоги — за рабочий день, который только что закончился
    rows = [r for r in db.recent_orders(start) if start <= r[3] <= now]
    st = [db.get_setting(f"ostatus:{oid}") or "" for oid, _c, _o, _t in rows]
    left = [oid for (oid, _c, _o, _t) in rows if not _answered(oid)]
    waited = [(c, t) for c, t in telegram_bot.waiting_clients() if start <= t <= now]
    o_, c_ = config.DAY_OPEN, config.DAY_CLOSE
    text = (f"📊 Итоги дня {_biz_today(now - 300):%d.%m} (с {o_} до {c_}):\n"
            f"Всего заявок: {len(rows)}\n✅ подтверждено: {st.count('ok')}\n❌ нет в наличии: {st.count('no')}\n"
            f"✍️ флорист отвечает сам(а): {st.count('other')}\n⏳ не проверено: {st.count('check')}\n"
            f"💬 клиенту ещё не писали: {len(left)}")
    if waited:
        text += f"\n🙋 ждали сотрудника, но не ответили: {len(waited)}\n" + "\n".join(
            f"• {telegram_bot.client_name(c).split(' @')[0] or c.split(':', 1)[-1]}"
            + (f" · @{telegram_bot.client_name(c).split(' @')[1]}" if " @" in telegram_bot.client_name(c) else "")
            for c, _t in waited[:20])
    revs = []
    for r in db._exec("SELECT key, value FROM settings WHERE key LIKE 'rev:%'").fetchall():
        try:
            v = json.loads(r["value"])
        except ValueError:
            continue
        if start <= int(v.get("ts") or 0) <= now:
            revs.append((int(r["key"][4:]), v))
    if revs:
        text += "\n\n⭐ Отзывы клиентов:"
        for oid, v in sorted(revs):
            text += f"\n• №{db.order_no(oid)} — {v.get('s')} из 5" + (f": «{v['why'][:150]}»" if v.get("why") else "")
    if left:
        text += "\n\nКлиенту не писали — нажмите номер, чтобы открыть заявку:"
    return text, left[-24:]


def _send_to_staff(text, ids):
    rows = [[{"text": _num(i), "callback_data": f"show:x:{i}"} for i in ids[k:k + 4]] for k in range(0, len(ids), 4)]
    for chat in telegram_bot.staff_chats():
        telegram_bot.send(chat, text, **({"reply_markup": {"inline_keyboard": rows}} if rows else {}),
                          **({"disable_notification": True} if telegram_bot.quiet_now() else {}))


def _remind_unchecked():
    """Заявку никто не проверил (не нажал кнопку) 15 минут — напоминаем со звонком; потом ещё раз через 15 и 30 мин.
    Ночью (тихие часы) не напоминаем — утром она будет в «📭 Без ответа»."""
    if telegram_bot.quiet_now():
        return
    now = time.time()
    for oid, client, _o, created in db.recent_orders(now - 2 * 3600):
        if db.get_setting(f"ostatus:{oid}") != "check":
            continue
        n = int(db.get_setting(f"oremind:{oid}") or 0)
        mins = int((now - created) // 60)
        period = 5 if _o.get("_срочно") and _o.get("получение") != "самовывоз" else config.REMIND_MIN
        if n < 3 and mins >= period * (n + 1):
            db.set_setting(f"oremind:{oid}", n + 1)
            telegram_bot.notify_staff(client, f"⏰ Заявка №{db.order_no(oid)} не проверена уже {_dur(mins)}! Нажмите номер и проверьте.",
                                      buttons=[[{"text": f"№{db.order_no(oid)}", "callback_data": f"show:x:{oid}"}]])
            telegram_bot.ring(oid, lambda o=oid: db.get_setting(f"ostatus:{o}") == "check", client)


def _daily_loop():
    """Каждый день: в DAY_CLOSE — итоги дня; утром в MORNING_AT — свежий список «Заказы на сегодня»."""
    while True:
        try:
            now = datetime.datetime.now(_MSK_TZ)
            hm, day = now.strftime("%H:%M"), now.strftime("%Y-%m-%d")
            if hm >= config.DAY_CLOSE and db.get_setting("daily_sum") != day:
                db.set_setting("daily_sum", day)
                _send_to_staff(*day_summary())
                # Новый рабочий день: кнопки внизу с обнулёнными цифрами (старое — в итогах выше, по номерам).
                for chat in telegram_bot.staff_chats():
                    telegram_bot.send(chat, f"🌙 Магазин закрыт. Счётчики с нуля — принимаем заказы на "
                                            f"{_biz_today():%d.%m}. Что не успели — в итогах выше, нажмите номер.",
                                      reply_markup=telegram_bot.staff_kb(), disable_notification=True)
            if config.MORNING_AT <= hm < "11:00" and db.get_setting("daily_morning") != day:   # только утром
                db.set_setting("daily_morning", day)
                text, ids = on_report("today")
                _send_to_staff("☀️ Доброе утро! " + text, ids)
            if config.QA_NIGHT_N > 0 and config.QA_NIGHT_AT <= hm < "06:00" and db.get_setting("qa_night") != day:
                db.set_setting("qa_night", day)
                run_qa(["--next", str(config.QA_NIGHT_N)], "🌙 Ночная проверка")
            _remind_unchecked()
        except Exception as e:                                      # отчёт не должен ронять бота
            log.warning("Ежедневный отчёт не удался: %s", e)
        time.sleep(60)


# ---------- «Тайный покупатель»: бот проверяет сам себя (tools/qa_shopper.py) ----------
# Отдельный процесс с отдельной базой (cache/qa/qa.db), вся отправка в Telegram там подменена — клиенты и флористы
# ничего не получают. Отчёт — только владельцу бота (config.QA_REPORT_TO).
_qa_lock = threading.Lock()
QA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache", "qa")


def run_qa(args, title="🕵️ Проверка"):
    """Запускает тайного покупателя в фоне. False — уже идёт другая проверка."""
    if not config.QA_ENABLED or not config.QA_REPORT_TO or not _qa_lock.acquire(blocking=False):
        return False

    def work():
        to = config.QA_REPORT_TO
        try:
            root = _REPO_ROOT
            os.makedirs(QA_DIR, exist_ok=True)
            if os.path.exists(os.path.join(QA_DIR, "dialogs.txt")):      # прошлые переписки — не теряем
                os.replace(os.path.join(QA_DIR, "dialogs.txt"), os.path.join(QA_DIR, "dialogs_prev.txt"))
            for name in ("report.txt", "live.json", "stop"):
                if os.path.exists(os.path.join(QA_DIR, name)):
                    os.remove(os.path.join(QA_DIR, name))
            env = dict(os.environ)
            env.pop("DB_PATH", None)
            env["QA_SPEND"] = "1"                          # расход проверки считаем отдельно (свой дневной лимит)
            p = subprocess.run([sys.executable, "-m", "tools.qa_shopper"] + list(args), cwd=root, env=env,
                               capture_output=True, text=True, timeout=4 * 3600)
            try:
                with open(os.path.join(QA_DIR, "report.txt"), encoding="utf-8") as f:
                    rep = f.read()
            except OSError:
                rep = "❌ Проверка не завершилась:\n" + (p.stderr or p.stdout or "")[-1500:]
            rep = f"{title}\n{rep}"
            _qa_active_clear()
            for i in range(0, len(rep), 3800):
                telegram_bot.send(to, rep[i:i + 3800], disable_notification=True)
            path = os.path.join(QA_DIR, "dialogs.txt")
            if os.path.exists(path):
                with open(path, "rb") as f:
                    telegram_bot.call("sendDocument", chat_id=to, caption="Все переписки тайного покупателя",
                                      disable_notification=True,
                                      files={"document": (f"проверка_{datetime.date.today():%d.%m}.txt", f)})
        except Exception as e:
            log.warning("Тайный покупатель не удался: %s", e)
            telegram_bot.send(to, f"❌ Тайный покупатель не удался: {e}")
        finally:
            _qa_lock.release()

    threading.Thread(target=work, daemon=True).start()
    return True


def qa_key():
    """Ключ живой страницы /qa?key=… — из токена бота (его нет в репозитории), чтобы кнопки не нажал чужой."""
    import hashlib
    return hashlib.sha256(("qa:" + config.TELEGRAM_TOKEN).encode()).hexdigest()[:12] if config.TELEGRAM_TOKEN else ""


def qa_link():
    base = config.PUBLIC_BASE_URL or "https://186-246-61-173.sslip.io"
    return f"{base}/qa?key={qa_key()}"


def qa_stop():
    """«Стоп»: тайный покупатель заканчивает текущий ход, присылает отчёт о том, что успел."""
    _qa_active_clear()
    if not _qa_lock.locked():
        return False
    os.makedirs(QA_DIR, exist_ok=True)
    open(os.path.join(QA_DIR, "stop"), "w").close()
    return True


QA_ACTIVE = os.path.join(QA_DIR, "active.json")   # «Старт» нажат и ещё не «Стоп» — после перезапуска бота продолжаем


def _qa_active_clear():
    try:
        os.remove(QA_ACTIVE)
    except OSError:
        pass


def qa_start(hours=None):
    hours = float(hours or config.QA_MAX_HOURS)
    ok = run_qa(["--loop", "--hours", f"{hours:.2f}"], "🕵️ Проверка остановлена")
    if ok and hours == float(config.QA_MAX_HOURS):
        os.makedirs(QA_DIR, exist_ok=True)
        with open(QA_ACTIVE, "w") as f:
            json.dump({"until": time.time() + hours * 3600}, f)
    return ok


def qa_resume_after_restart():
    """Бот перезапустился (обновление с правками), а проверка была запущена — продолжаем её сами."""
    if not config.QA_ENABLED:
        _qa_active_clear()
        return
    try:
        with open(QA_ACTIVE) as f:
            left = (json.load(f).get("until", 0) - time.time()) / 3600
    except (OSError, ValueError):
        return
    if left > 0.05:
        time.sleep(20)
        try:
            tag = json.load(open(QA_ACTIVE)).get("tag")
        except (OSError, ValueError):
            tag = None
        if tag:
            run_qa(["--loop", "--tag", tag, "--hours", f"{left:.2f}"], "🌹 Проверка остановлена")
        else:
            qa_start(left)
    else:
        _qa_active_clear()


def on_qa(arg):
    """Команда /qa: (текст ответа, ссылка на живую страницу с кнопками Старт/Стоп)."""
    return _on_qa(arg), qa_link()


def _on_qa(arg):
    """Команда /qa (только владелец): «/qa» — несколько случайных разговоров, «/qa все» — все,
    «/qa roses_tomorrow,night» — выбранные, «/qa список» — какие есть."""
    a = (arg or "").strip().lower()
    if a in ("стоп", "stop", "остановить", "хватит"):
        return ("⏹ Останавливаю — отчёт пришлю через минуту." if qa_stop() else "Проверка сейчас не идёт.")
    if not config.QA_ENABLED:
        return "⏸ Тайный покупатель выключен, чтобы не тратить деньги на ИИ. Включить — попросите в чате с Claude."
    if a in ("мама", "мамы", "день матери", "mom"):
        if not run_qa(["--loop", "--tag", "mom_", "--hours", str(config.QA_MAX_HOURS)], "💐 Проверка «День матери» остановлена"):
            return "⏳ Проверка уже идёт. Остановить — /qa стоп"
        os.makedirs(QA_DIR, exist_ok=True)
        with open(QA_ACTIVE, "w") as f:
            json.dump({"until": time.time() + config.QA_MAX_HOURS * 3600, "tag": "mom_"}, f)
        return f"💐 Начал проверку «День матери»: 16 разговоров (маме розы, 29 ноября, всё одним сообщением…).\nСмотреть: {qa_link()}"
    if a in ("дерево", "ветки", "tree"):
        if not run_qa(["--loop", "--tag", "tree_", "--hours", str(config.QA_MAX_HOURS)], "🌳 Проверка «дерево» остановлена"):
            return "⏳ Проверка уже идёт. Остановить — /qa стоп"
        os.makedirs(QA_DIR, exist_ok=True)
        with open(QA_ACTIVE, "w") as f:
            json.dump({"until": time.time() + config.QA_MAX_HOURS * 3600, "tag": "tree_"}, f)
        return ("🌳 Начал проверку «дерево»: все развилки — город × доставка/самовывоз × открытка да/нет/без текста × "
                f"интервал/точно к × упаковка. Проверяю, что в заявке ровно то, что выбрал клиент.\nСмотреть: {qa_link()}")
    if a in ("жёстко", "жестко", "жесть", "hard"):
        if not run_qa(["--loop", "--tag", "hard_", "--hours", str(config.QA_MAX_HOURS)], "🥊 Проверка «жёстко» остановлена"):
            return "⏳ Проверка уже идёт. Остановить — /qa стоп"
        os.makedirs(QA_DIR, exist_ok=True)
        with open(QA_ACTIVE, "w") as f:
            json.dump({"until": time.time() + config.QA_MAX_HOURS * 3600, "tag": "hard_"}, f)
        return ("🥊 Начал проверку «жёстко»: 20 злых и запутанных клиентов — опечатки, капс, противоречат себе, грубят, "
                "отвечают не по порядку, «ага/+», огромные сообщения, хитрый текст открытки, путают город. По всем веткам; "
                f"заявку сверяю с тем, что выбрал клиент.\nСмотреть: {qa_link()}")
    if a in ("сайт", "site"):
        if not run_qa(["--loop", "--tag", "site_", "--hours", str(config.QA_MAX_HOURS)], "🌐 Проверка «с сайта» остановлена"):
            return "⏳ Проверка уже идёт. Остановить — /qa стоп"
        os.makedirs(QA_DIR, exist_ok=True)
        with open(QA_ACTIVE, "w") as f:
            json.dump({"until": time.time() + config.QA_MAX_HOURS * 3600, "tag": "site_"}, f)
        return f"🌐 Начал проверку «с сайта»: клиент пишет номер букета с сайта или жмёт «Купить в TELEGRAM».\nСмотреть: {qa_link()}"
    if a in ("розы", "roses"):
        if not run_qa(["--loop", "--tag", "rose_", "--hours", str(config.QA_MAX_HOURS)], "🌹 Проверка «розы» остановлена"):
            return "⏳ Проверка уже идёт. Остановить — /qa стоп"
        os.makedirs(QA_DIR, exist_ok=True)
        with open(QA_ACTIVE, "w") as f:
            json.dump({"until": time.time() + config.QA_MAX_HOURS * 3600, "tag": "rose_"}, f)
        return f"🌹 Начал проверку «розы»: 32 разных вопроса про розы (без «здравствуйте», 51 роза, 60 см, поштучно…).\nСмотреть: {qa_link()}"
    if a in ("", "старт", "start", "начать"):
        if not qa_start():
            return f"⏳ Проверка уже идёт. Остановить — /qa стоп\nСмотреть: {qa_link()}"
        return (f"🕵️ Начал проверку: тестовые клиенты (в т.ч. «неудобные») пишут боту по кругу, пока не скажете стоп "
                f"(сама остановится через {config.QA_MAX_HOURS:g} ч — чтобы не тратить ИИ зря).\n"
                "Клиентам и флористам ничего не уходит.\n"
                f"Смотреть вживую и кнопка «Стоп»: {qa_link()}\nОстановить здесь — /qa стоп")
    if a in ("список", "list"):
        try:
            out = subprocess.run([sys.executable, "-m", "tools.qa_shopper", "--list"], capture_output=True, text=True,
                                 timeout=120, cwd=_REPO_ROOT)
            return "Разговоры тайного покупателя:\n" + out.stdout[-3500:]
        except Exception as e:
            return f"Не получилось: {e}"
    if a in ("все", "всё", "all"):
        args, what = ["--all"], "все разговоры (это долго — час и больше, и тратит ИИ)"
    elif re.fullmatch(r"\d{1,3}", a):
        args, what = ["--n", a], f"{a} случайных разговоров"
    elif a:
        args, what = ["--only", a.replace(" ", "")], f"разговоры: {a}"
    else:
        args, what = ["--n", str(config.QA_N)], f"{config.QA_N} случайных разговоров"
    if not run_qa(args):
        return "⏳ Проверка уже идёт — пришлю отчёт, когда закончится."
    return (f"🕵️ Запустил тайного покупателя: {what}.\nКлиентам и флористам ничего не уходит. "
            f"Отчёт пришлю сюда, когда закончится.\nСмотреть вживую: {qa_link()}")


def _compact(value, limit):
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[:limit-1] + "…"


def _card_rows(chat, user, unanswered=False):
    # Повторно проверяем доступ и даты при каждом нажатии, в том числе в старых сообщениях.
    if not user or (str(chat) != str(user) and str(chat) != str(config.TELEGRAM_ORDERS_CHAT)):
        return []
    staff = telegram_bot.staff_city(user)
    today = _biz_today()
    rows = []
    for oid, client, o, created in db.recent_orders(time.time() - 7 * 86400):
        day = _order_day(o, created)
        if unanswered:
            if created < _day_start() or _answered(oid):
                continue
        elif day not in (today, today + datetime.timedelta(days=1)):
            continue
        shop = db.get_setting(f"cardshop:{oid}") or catalog.match_city(str(o.get("город") or ""))
        if staff == "off" or (staff != "all" and staff != shop):
            continue
        rows.append((day, oid, client, o, shop))
    if unanswered:
        return sorted(rows,key=lambda r:(db.get_setting(f"ostatus:{r[1]}")!="check",r[1]))
    return sorted(rows, key=lambda r: (r[0], -r[1]))


def _card_text(row, letter):
    day, oid, client, o, shop = row
    pickup = o.get("получение") == "самовывоз"
    when = o.get("время")
    if not pickup:
        when = "⚡ срочно" if o.get("_срочно") else brain._delivery_window(o.get("дата"), when, shop) or when
    items = o.get("товары") or []
    first = items[0] if items else {}
    more = f" +{len(items)-1}" if len(items) > 1 else ""
    pack = _compact(o.get("упаковка"), 16)
    status = _MARKS.get(db.get_setting(f"ostatus:{oid}"), "статус неизвестен")
    if db.get_setting(f"odelivered:{oid}"):
        status = "✅ выдан" if pickup else "✅ доставлен"
    price = o.get("сумма_товаров")
    cost = f"{price} ₽" if price is not None else "сумма уточняется"
    if not pickup:
        fee = str(o.get("доставка_цена"))
        cost += f" + {fee} ₽" if fee.isdigit() else " + доставка"
    changed = " 🔔 Изменения" if db.get_setting(f"cardlog:{oid}") else ""
    return (f"{letter} · {_num(oid)} · {day:%d.%m} · {_compact(when, 20) or 'время уточнить'}\n"
            f"{'🏪 Самовывоз' if pickup else '🚗 Доставка'} · {_compact(o.get('город') or shop, 22)}\n"
            f"{first.get('кол-во', 1)} × {_compact(first.get('название') or 'Товар', 24)}{more}"
            f"{' · 🎀 ' + pack if pack and pack != '—' else ''}\n{cost} · {status}{changed}")


def _jump_button(chat, client, mid, label, action, number):
    button = {"text": label}
    group = re.fullmatch(r"-100([1-9]\d*)",str(chat))
    if group and mid and db.client_for_staff_message(chat,int(mid)) == client:
        button["url"] = f"https://t.me/c/{group[1]}/{int(mid)}"
    else:
        button["callback_data"] = f"cards:{action}:{number}"
    return button


def _wait_rows(chat,user):
    staff = telegram_bot.staff_city(user)
    if staff == "off":
        return []
    def visible(client):
        city = db.get_city(client)
        return staff=="all" or city not in catalog.city_names or city==staff
    rows = []
    for client,ts in _human_waiting():
        if not visible(client):
            continue
        msgs = json.loads(db.get_setting(f"awaitmsgs:{client}") or "[]")
        entry = next((x for x in reversed(msgs) if str(x["c"])==str(chat)
                      and db.client_for_staff_message(chat,x["m"])==client),{})
        mid = entry.get("m")
        # Номер строки меняется при обновлении. Кнопка привязана к конкретному ожиданию.
        key = f"{chat}:{client}:{ts}:{mid}".encode()
        token = int.from_bytes(hashlib.sha256(key).digest()[:7],"big")
        rows.append((ts,client,mid,"request",token,entry.get("t","")))
    for rec in _photo_questions():
        client, qid = rec["client"], rec["qid"]
        if visible(client):
            mid = db.get_setting(f"phref:{qid}:{chat}")
            rows.append((rec["ts"],client,mid,"picture",qid,rec.get("q") or "Есть такой букет?"))
    return sorted(rows,key=lambda r:r[0])


def _open_wait(chat,row):
    ts,client,mid,kind,key,body = row
    if mid and db.client_for_staff_message(chat,int(mid)) != client:
        mid = None
    reply = {"reply_parameters":{"message_id":int(mid),"allow_sending_without_reply":True}} if mid else {}
    write = [{"text":"💬 Ответить","callback_data":"write:x:0"}]
    msg = None
    if kind=="picture" and mid:
        msg = telegram_bot.call("copyMessage",chat_id=chat,from_chat_id=chat,message_id=int(mid),
            reply_markup={"inline_keyboard":_availability_buttons(key)+[write]},**reply)
    if not msg:
        name = telegram_bot.client_name(client) or "Клиент"
        if kind=="picture":
            body = f"Фото недоступно · вопрос №{key}\n{body}"
        if not body:
            body = "Клиент ждёт ответа сотрудника. Исходное сообщение недоступно."
        body = body.split("Бот молчит с ним",1)[0].strip()
        text = f"{name} · ждёт {_dur((time.time()-ts)//60)}\n\n{body}"
        msg = telegram_bot.send(chat,text,reply_markup={"inline_keyboard":[write]},**reply)
    if msg:
        db.link_staff_message(chat,msg["message_id"],client)
        if kind == "request" and mid:
            telegram_bot.copy_question_ref(chat, mid, msg["message_id"])
    return msg


def _queue_page(chat,action,rows,page,message_id):
    title = {"orders":"📋 Заказы","unanswered":"📭 Без ответа","waiting":"🙋 Ждут сотрудника"}[action]
    size = 6
    pages = max(1,(len(rows)+size-1)//size)
    page = min(page,pages-1)
    buttons = []
    if action=="orders" and rows:
        buttons.append([{"text":"По две карточки на экране","callback_data":"cards:open:0"}])
    for row in rows[page*size:(page+1)*size]:
        if action=="waiting":
            ts,client,mid,kind,key,body = row
            name = _compact(telegram_bot.client_name(client).split(" @")[0],16) or "Клиент"
            topic = "Фото" if kind=="picture" else "Доставка" if "стоимость доставки" in body.lower() else "Вопрос"
            label = f"{name} · {topic} · {_dur((time.time()-ts)//60)} ›"
        else:
            day,key,client,o,shop = row
            mid = db.get_setting(f"orderref:{key}:{chat}")
            kind = "unread" if action=="unanswered" else "detail"
            first = (o.get("товары") or [{}])[0]
            what = _compact(first.get("название") or o.get("заказчик") or "Заказ",14)
            when = "Срочно" if o.get("_срочно") else _compact(o.get("время"),11)
            mark = "⏳ " if db.get_setting(f"ostatus:{key}")=="check" else ""
            date = day.strftime("%d.%m") if day else "Дата?"
            label = f"{mark}{_num(key)} · {date} {when} · {what} ›"
        buttons.append([_jump_button(chat,client,mid,label,kind,key)])
    def nav(text,i):
        return {"text":text,"callback_data":f"cards:{action}:{i}"}
    controls = [nav("Обновить",page)]
    if page:
        controls.insert(0,nav("←",page-1))
    if page+1<pages:
        controls.append(nav("→",page+1))
    text = f"{title} · {len(rows)}"
    if pages>1:
        text += f"  |  {page+1} из {pages}"
    text += "\nНажмите на строку, чтобы открыть заявку." if rows else "\nСписок пуст."
    markup = {"inline_keyboard":buttons+[controls]}
    if message_id:
        return telegram_bot.call("editMessageText",chat_id=chat,message_id=message_id,text=text,reply_markup=markup)
    kb = telegram_bot.staff_kb()
    encoded = json.dumps(kb,ensure_ascii=False)
    if db.get_setting(f"kbshown:{chat}")!=encoded:
        if telegram_bot.send(chat,title,reply_markup=kb):
            db.set_setting(f"kbshown:{chat}",encoded)
            text = text.replace(title+" · ","Всего ",1)
    return telegram_bot.send(chat,text,reply_markup=markup)


def on_cards(chat, user, action="page", number=0, message_id=None):
    if not user or (str(chat)!=str(user) and str(chat)!=str(config.TELEGRAM_ORDERS_CHAT)):
        return
    if action in ("waiting","request","picture"):
        rows = _wait_rows(chat,user)
        if action=="waiting":
            return _queue_page(chat,action,rows,number,message_id)
        row = next((r for r in rows if r[3]==action and r[4]==number),None)
        if not row:
            return telegram_bot.send(chat,"Заявка уже закрыта или недоступна. Обновите список.")
        return _open_wait(chat,row)
    rows = _card_rows(chat, user, unanswered=action in ("unanswered","unread"))
    if action in ("orders","unanswered"):
        return _queue_page(chat,action,rows,number,message_id)
    if action != "page":
        row = next((r for r in rows if r[1] == number), None)
        if not row:
            return telegram_bot.send(chat, "Заказ недоступен. Обновите список.")
        day, oid, client, o, shop = row
        if action in ("detail","unread"):
            return on_show(chat, oid, compact=True)
        label = f"{_num(oid)} · {day:%d.%m} · {_compact(o.get('город'), 24)}"
        if action == "reply":
            msg = telegram_bot.send(chat, f"✍️ {label}\nОтвет на это сообщение уйдёт клиенту.",
                                    reply_markup={"force_reply": True, "input_field_placeholder": "Ответ клиенту…"})
            if msg:
                db.link_staff_message(chat, msg["message_id"], client)
        if action == "photo":
            sent = set()
            for item in o.get("товары") or []:
                code = str(item.get("код") or "").strip().lower()
                obj = catalog.get(code, shop) if code and shop in catalog.city_names else None
                if not code and shop in catalog.city_names:
                    title = str(item.get("название") or "").strip().casefold()
                    matches = [it for it in catalog.get_city(shop).by_code.values()
                               if title and it["title"].strip().casefold() == title]
                    if len(matches) == 1:
                        obj = matches[0]
                        code = obj["code"]
                if obj and obj.get("images") and code not in sent:
                    if telegram_bot.send_photo(chat, obj, caption=f"{telegram_bot.STAFF_PHOTO_MARK} {label}\n{obj['title']}", link=False):
                        sent.add(code)
            if not sent:
                telegram_bot.send(chat, f"{label} · Фото из каталога недоступно.")
        return

    page = min(number, max(0, (len(rows)-1)//2))
    cards, buttons = [], []
    for letter, row in zip(("А", "Б"), rows[2*page:2*page+2]):
        cards.append(_card_text(row, letter))
        buttons.append([{"text": f"{letter} · {title}", "callback_data": f"cards:{key}:{row[1]}"}
                        for key, title in (("photo", "Фото"), ("detail", "Детали"), ("reply", "Ответить"))])
    nav = [{"text": f"↻ Обновить · {page+1}/{max(1,(len(rows)+1)//2)}", "callback_data": f"cards:page:{page}"}]
    if page:
        nav.insert(0, {"text": "←", "callback_data": f"cards:page:{page-1}"})
    if 2*page+2 < len(rows):
        nav.append({"text": "→", "callback_data": f"cards:page:{page+1}"})
    markup = {"inline_keyboard": buttons + [nav]}
    text = "\n\n".join(cards) or "На сегодня и завтра доступных заказов нет."
    if message_id:
        return telegram_bot.call("editMessageText", chat_id=chat, message_id=message_id, text=text, reply_markup=markup)
    return telegram_bot.send(chat, text, reply_markup=markup)


def on_show(chat, order_id, compact=False):
    """Кнопка «№17» под списком — присылаем эту заявку целиком; не разобрана — снова с кнопками."""
    row = db.get_order(order_id)
    if not row:
        telegram_bot.send(chat, "Заявка не найдена.")
        return
    client, o = row
    card = _format_order(order_id, client, type("R", (), {"order": o})())
    st = db.get_setting(f"ostatus:{order_id}") or ""
    if compact:
        if st != "check":
            card = card.rsplit("👉 Клиенту НЕ подтверждали заказ", 1)[0].rstrip()
        history = db.get_setting(f"cardlog:{order_id}")
        if history:
            card = "🔔 Последние изменения\n" + history + "\n\n" + card
    if st and st != "check":
        who = db.get_setting(f"owho:{order_id}") or ""
        card += f"\n\n✅ Уже отмечено: {CHECK_ACTIONS.get(st, (st,))[0]}" + (f" — {who}" if who else "")
    extra = {}
    buttons = _check_buttons(order_id) if st=="check" else []
    if compact:
        mid = db.get_setting(f"orderref:{order_id}:{chat}")
        if mid and db.client_for_staff_message(chat,int(mid)) == client:
            extra["reply_parameters"] = {"message_id":int(mid),"allow_sending_without_reply":True}
        buttons.append([{"text":"💬 Ответить","callback_data":"write:x:0"}])
    if buttons:
        extra["reply_markup"] = {"inline_keyboard":buttons}
    msg = telegram_bot.send(chat,card,**extra)
    if msg:
        db.link_staff_message(chat, msg["message_id"], client)


# ---------- Оплата через СБП Точки: кнопка «💳 Оплата» → QR и ссылка ИМЕННО этому клиенту ----------

def _order_total(o):
    """(сумма товаров, доставка или None, если доставку назначает флорист)."""
    try:
        goods = int(float(o.get("сумма_товаров") or 0))
    except (TypeError, ValueError):
        goods = 0
    if (o.get("получение") or "").lower().startswith("самовывоз"):
        return goods, 0
    dp = str(o.get("доставка_цена") or "").strip()
    return goods, (int(dp) if dp.isdigit() else None)


def on_pay(order_id, action):
    """«💳 Оплата» под подтверждённой заявкой (action = go) или сумма (action = число) → QR клиенту."""
    row = db.get_order(order_id)
    if not row:
        return "Заявка не найдена."
    client, o = row
    if not payments.configured():
        return "Оплата через Точку ещё не подключена (нужен ключ API Точки на сервере)."
    if action == "go":
        goods, delivery = _order_total(o)
        if delivery is None:                       # доставку назначает флорист — спрашиваем итоговую сумму
            sent = telegram_bot.notify_staff(
                client, f"💳 Заказ №{db.order_no(order_id)}: товары {goods} ₽ + доставка.\n"
                        "Ответьте на это сообщение ИТОГОВОЙ суммой (например, 3143) — бот отправит клиенту QR и ссылку.",
                buttons=[[{"text": f"💳 Отправить {goods} ₽ (без доставки)", "callback_data": f"pay:{goods}:{order_id}"}]])
            for chat, mid in sent or []:
                db.set_setting(f"payprompt:{chat}:{mid}", order_id)
            return "Укажите итоговую сумму — ответом на сообщение бота."
        amount = goods + delivery
    elif str(action).isdigit():
        amount = int(action)
    else:
        return "Не поняла сумму."
    if amount <= 0:
        return "Сумма заказа неизвестна — ответьте на сообщение бота итоговой суммой."
    try:
        link, png, qrc = payments.create_qr(amount, f"Заказ №{db.order_no(order_id)}, {config.SHOP_NAME}".strip(", "))
    except Exception as e:
        log.warning("Точка: QR не создан: %s", e)
        return f"Не получилось создать QR в Точке: {str(e)[:120]}"
    text = (f"Оплата заказа №{db.order_no(order_id)} — {amount} ₽ 🌸\nОткройте ссылку — откроется приложение вашего банка:\n{link}"
            "\nИли отсканируйте QR-код. После оплаты мы сразу увидим её.")
    with _client_locks[client]:
        if png:
            telegram_bot.send_client_photo_bytes(client, png, text)
        else:
            _send_text(client, text)
        db.add_message(client, "assistant", text)
    if qrc:
        db.set_setting(f"payqr:{order_id}", qrc)
        threading.Thread(target=_watch_payment, args=(order_id, client, qrc, amount), daemon=True).start()
    return f"Отправила клиенту QR и ссылку на {amount} ₽ 💳"


def _watch_payment(order_id, client, qrc, amount):
    """Проверяем каждые 30 с (до 3 ч): оплатил — сообщаем флористу и благодарим клиента."""
    for _ in range(360):
        time.sleep(30)
        if payments.is_paid(qrc):
            telegram_bot.notify_staff(client, f"💰 Заказ №{db.order_no(order_id)} ОПЛАЧЕН — {amount} ₽")
            thanks = "Оплата получена, спасибо! 🌸"
            _send_text(client, thanks)
            db.add_message(client, "assistant", thanks)
            return


# Заказ по фото: уточняем намерение, один букет и магазин до отправки карточки.
PHOTO_WAIT_SEC = 3          # несколько фото (альбом) приходят пачкой — ждём, пока придут все
PHOTO_NUDGE_SEC = 90        # прислал фото и молчит — через полторы минуты спросим, что подсказать
_photo_timers = {}


def _photo_buf(client):
    try:
        return json.loads(db.get_setting(f"cphotos:{client}") or "") or {}
    except ValueError:
        return {}


def _save_photo_buf(client, buf):
    if buf.get("photos"):
        db.set_setting(f"cphotos:{client}", json.dumps(buf, ensure_ascii=False))
    else:
        db.del_setting(f"cphotos:{client}")


def _later(client, sec, fn):
    old = _photo_timers.pop(client, None)
    if old:
        old.cancel()
    t = threading.Timer(sec, fn, args=(client,))
    t.daemon = True
    _photo_timers[client] = t
    t.start()


def on_client_photo(client, photo, caption=""):
    """Клиент прислал фото (Telegram file_id или ссылка из Инстаграма) — запоминаем и ждём остальные/текст."""
    _last_incoming[client] = time.monotonic_ns()
    _cancel_hint(client)
    with _client_locks[client]:
        if db.get_setting("photo_manual:" + client):
            _manual_message(client, "[фото] " + caption, photo)
            return
        if db.is_paused(client):
            if _complaint_open(client):     # фото к жалобе — сразу флористу
                db.add_message(client, "user", "[клиент прислал фото к жалобе]" + (f": {caption}" if caption else ""))
                telegram_bot.notify_staff_photo(client, photo, f"😡 Фото к жалобе\n{_label(client)}"
                                                               + (f"\n«{caption}»" if caption else ""))
            return                          # клиента ведёт флорист — он и видит фото в чате
        buf = _photo_buf(client)
        if not buf:
            buf["context"] = [] if po.current(client) else photo_flow.users(client)[-3:]
        if po.INTENT.search(caption) and not po.OTHER.search(caption) and not re.search("открытк", caption, re.I):
            po.invalidate(client)
        if photo in buf.get("photos", []):
            return
        buf.setdefault("photos", []).append(photo)
        buf.setdefault("captions", []).append(caption)
        if caption:
            buf.setdefault("texts", []).append(caption)
        _save_photo_buf(client, buf)
        db.add_message(client, "user", "[клиент прислал фото]" + (f": {caption}" if caption else ""))
    _later(client, PHOTO_WAIT_SEC, _photos_settled)


def _photos_settled(client):
    with _client_locks[client]:
        if db.is_paused(client):
            return
        buf = _photo_buf(client)
        if not buf.get("photos"):
            return
        _photo_question(client, buf)


def _brief(client):
    """Всё, что уже известно о заказе, — чтобы флорист за пару секунд понял, что нужно."""
    o = brain._known_order(client)
    city = db.get_city(client)
    ok = lambda v: brain._meaningful(v) and str(v).strip() not in ("—", "...", "…")
    when = " ".join(str(o.get(k)).strip() for k in ("дата", "время") if ok(o.get(k)))
    if not when:                                   # из слов клиента: «на завтра к 15:00»
        facts = brain._known_facts([m["content"] for m in db.history(client, 60) if m["role"] == "user"])
        raw = next((f.split(":", 1)[1].strip(" «»") for f in facts if f.startswith("дата")), "")
        bits = re.findall(r"сегодня|завтра|послезавтра|\d{1,2}[./]\d{1,2}|\d{1,2}\s+[а-я]+бря|\d{1,2}\s+(?:января|февраля|марта|"
                          r"апреля|мая|июня|июля|августа)|(?:к|в|на|до|после)\s*\d{1,2}(?::\d{2})?|\d{1,2}:\d{2}|утр\w*|"
                          r"вечер\w*|обед\w*", raw, re.I)
        when = " ".join(bits) or raw
    lines = [f"📍 Город: {city or 'ещё не указан (бот уточняет)'}", f"📅 Когда: {when or 'ещё не указали (бот уточняет)'}"]
    if ok(o.get("получение")):
        lines.append(f"🚗 {o['получение']}" + (f": {o['адрес']}" if ok(o.get("адрес")) else ""))
    return "\n".join(lines)


def _availability_buttons(qid):
    return [[{"text": "✅ Да, есть в наличии", "callback_data": f"ph:ok:{qid}"}],
            [{"text": "❌ Нет в наличии — напишу клиенту сама", "callback_data": f"ph:no:{qid}"}]]


def _avail_request(client, photo, head, rec):
    """Вопрос флористу «есть в наличии?» (фото клиента или букет из каталога) — с кнопками и данными заказа."""
    if rec.get("bouquet"):
        return photo_flow.start(client, photo, rec)
    qid = int(db.get_setting("phq_seq") or 0) + 1
    db.set_setting("phq_seq", qid)
    rec = dict(rec, client=client, ts=int(time.time()))
    db.set_setting(f"phq:{qid}", json.dumps(rec, ensure_ascii=False))
    text = f"{head}\n{_label(client)}\n{_brief(client)}\n\nЕсть в наличии?"
    buttons = _availability_buttons(qid)
    try:
        if photo:
            sent = telegram_bot.notify_staff_photo(client, photo, text, buttons=buttons)
        else:
            sent = telegram_bot.notify_staff(client, text, buttons=buttons)
    except Exception as exc:
        if not rec.get("replacement"):
            raise
        log.warning("Не удалось передать замену: %s", type(exc).__name__)
        sent = []
    if not sent and rec.get("replacement"):
        db.del_setting(f"phq:{qid}")
        return None
    for chat,mid in sent or []:
        db.set_setting(f"phref:{qid}:{chat}",str(mid))
    return qid


CONTINUE_NOTE = "А пока продолжим оформление 🌸"


def _photo_nudge(client):
    with _client_locks[client]:
        if db.is_paused(client):
            return
        buf = _photo_buf(client)
        if buf.get("photos") and not buf.get("texts") and not buf.get("nudged"):
            text = "Подскажите, пожалуйста, что вас интересует на фотографии? 🌸"
            _send_text(client, text)
            db.add_message(client, "assistant", text)
            buf["nudged"] = True
            _save_photo_buf(client, buf)


def _photo_delivery_reply(client, city, incoming):
    """A delivery price is a separate florist request, not the photo bouquet price."""
    reply = brain._delivery_inquiry(client, city, incoming, record=False)
    if reply and reply.question:
        try:
            sent = _ask_staff(client, reply, incoming)
        except Exception as exc:
            log.warning("Не удалось подтвердить отправку вопроса: %s", type(exc).__name__)
            sent = False
        if not sent:
            reply.text = "Пока не удалось передать вопрос о доставке. Повторите его, пожалуйста 🌸"
    return reply


def _photo_question(client, buf):
    """Выбрать один образец и магазин. Вызывать под блокировкой клиента."""
    texts = buf.get("texts", [])
    combined = " ".join(texts)
    if po.OTHER.search(combined) or re.search(r"отменить заказ|передумал", combined, re.I):
        _save_photo_buf(client, {})
        if po.CANCEL.search(combined):
            po.invalidate(client)
        photo_flow.say(client, "Подскажите, пожалуйста, чем помочь с этим фото?", _send_text)
        return
    if "context" not in buf:
        previous = photo_flow.users(client)
        if previous and previous[-1].startswith("[клиент прислал фото]"):
            previous.pop()
        buf["context"] = previous[-3:]
    if not buf.get("intent"):
        context = " ".join(buf["context"][-1:])
        if not (po.INTENT.search(combined) or re.search("открытк|конверт", combined, re.I)
                or re.search(r"по фото|такой букет|пришлю фото|повторить|сколько стоит", context, re.I)):
            _save_photo_buf(client, buf)
            photo_flow.say(client, "Подскажите, пожалуйста, что вас интересует на фотографии? 🌸", _send_text)
            return
        buf["intent"] = True
    if len(buf["photos"]) > 1:
        po.invalidate(client)
        n = texts[-1].strip(" .!") if texts and len(texts) > buf.get("pick_at", len(texts)) else ""
        n = {"первый":"1", "второй":"2", "третий":"3"}.get(n.lower(), n)
        if not re.fullmatch(r"[1-9][0-9]?", n) or int(n) > len(buf["photos"]):
            buf["pick_at"] = len(texts)
            _save_photo_buf(client, buf)
            photo_flow.say(client, f"Какой букет рассчитать? Укажите номер фото от 1 до {len(buf['photos'])} 🌸", _send_text)
            return
        buf["photos"] = [buf["photos"][int(n)-1]]
        texts.pop()
        captions = buf.get("captions", [])
        if len(captions) >= int(n) and sum(bool(x) for x in captions) > 1:
            texts[:] = [captions[int(n)-1]] + [t for t in texts if t not in captions]
    names = list(catalog.city_names)
    city = db.get_city(client)
    town_answer = None
    if not city:
        for t in reversed(texts):
            if catalog.match_city(t):
                city, town_answer = catalog.match_city(t), t
                break
    if not city and buf.get("asked_city"):
        # Только ответ ПОСЛЕ меню, а не цифра из подписи к фотографии.
        answer = texts[-1].strip(" .!?") if len(texts) > buf.get("city_text_count", 0) else ""
        numbers = {"один": "1", "одна": "1", "первый": "1", "первая": "1",
                   "два": "2", "второй": "2", "вторая": "2", "три": "3", "третий": "3", "третья": "3"}
        num = numbers.get(answer.lower(), answer)
        if num in ("1", "2") and int(num) <= len(names):
            city, town_answer = names[int(num) - 1], texts[-1]
        elif num == "3" or re.fullmatch(r"друг(?:ой город|ое|ой населённый пункт)", answer, re.I):
            text = brain.OTHER_CITY_Q
        elif (place := brain._outside_city_name(answer)):
            text = brain._outside_city_reply(place)
        else:
            text = brain.SHORT_CITY
    elif not city:
        text = f"Сейчас спрошу флориста про фото 🌸\n{brain.SHORT_CITY}"
    if not city:
        _send_text(client, text)
        db.add_message(client, "assistant", text)
        buf["asked_city"] = True
        buf["city_text_count"] = len(texts)
        _save_photo_buf(client, buf)
        return
    if town_answer is not None:
        db.set_city(client, city)
        db.set_setting(f"delivery_town:{client}", catalog.nearby_town(town_answer, city))
    question = " ".join(t for t in texts if not (catalog.match_city(t) and len(t) < 30)
                        and not re.fullmatch(r"\s*\d\s*", t)
                        and not (buf.get("asked_city") and re.fullmatch(
                            r"\W*(?:один|одна|первый|первая|два|второй|вторая|три|третий|третья|другой город|другое|другой населённый пункт)\W*", t, re.I))) or "есть такой?"
    card = bool(re.search(r"открытк|конверт", " ".join(texts), re.I))
    # Смотрим, что на фото: селфи / еда / вещи — флористу не шлём (это не букет); открытка — спрашиваем про открытку.
    kinds = [llm.classify_image(telegram_bot.photo_bytes(p)) for p in buf["photos"]]
    if kinds and all(k == "другое" for k in kinds):
        text = "На фото не вижу цветов 🙂 Пришлите, пожалуйста, фото букета или открытки, которую хотите, — сразу спрошу флориста."
        _send_text(client, text)
        db.add_message(client, "assistant", text)
        _save_photo_buf(client, {})
        return
    if kinds and any(k == "открытка" for k in kinds) and not any(k in ("букет", "цветы") for k in kinds):
        card = True
    buf["photos"] = [p for p, k in zip(buf["photos"], kinds) if k != "другое"] or buf["photos"]
    if card:
        _avail_request(client, buf["photos"][0], f"📸 Открытка · {question}", {"card": True, "q": question, "n": 0})
        _save_photo_buf(client, {})
        photo_flow.say(client, "Уточню у флориста наличие открытки 🌸", _send_text)
        return
    po.invalidate(client)
    original = texts[0] if texts else " ".join(buf["context"][-1:])
    # A standalone delivery question can also answer the city's prompt.
    # Keep it separate from the bouquet budget, but on the same client history/card.
    delivery = next((t for t in reversed(texts) if brain._delivery_price_question(t)), "")
    context = buf["context"] + texts
    if delivery:
        context = [t for t in context if not brain._delivery_price_question(t)]
    q = po.new(client, buf["photos"][0], original, context)
    if delivery and delivery != original and delivery not in q["notes"]:
        q["notes"].append(delivery)
    requested = photo_flow.view_choice(original)
    qid = _avail_request(client, q["photo"], "📸 Букет", {"bouquet": q, "q": original})
    if not qid:
        _save_photo_buf(client, buf)
        photo_flow.say(client, "Не удалось передать фотографию флористу. Напишите «повторить» 🌸", _send_text)
        return
    _save_photo_buf(client, {})
    fare = _photo_delivery_reply(client, city, delivery) if delivery else None
    if requested:
        step = photo_flow.request_view(q, requested)
        photo_flow.refresh(q)
    elif fare and db.get_setting(f"delivq_need:{client}"):
        # Ask only the outstanding delivery-destination question.
        step = ""
    else:
        step = photo_flow.next_step(q)
        po.save(q)
    photo_flow.say(client, "\n\n".join(filter(None, (po.SENT, fare.text if fare else "", step))), _send_text)


def _manual_message(client, text, photo=None):
    db.add_message(client, "user", text)
    q = po.current(client)
    if q:
        po.capture(q, text)
        if photo:
            q.setdefault("attachments", []).append(photo)
        photo_flow.refresh(q)


def on_bouquet(qid, chat, user, mid, **kwargs):
    return photo_flow.handle(qid, _client_locks, _send_text, chat, user, mid, **kwargs)


def on_photo_button(qid, action):
    """Флорист нажал кнопку под фото клиента. Возвращает текст для флориста."""
    try:
        rec = json.loads(db.get_setting(f"phq:{qid}") or "")
    except ValueError:
        rec = None
    if not rec or action not in ("ok", "no", "other"):
        return "Вопрос не найден."
    if rec.get("done"):
        return "По этому фото уже ответили."
    client = rec["client"]
    rec["done"] = action
    db.set_setting(f"phq:{qid}", json.dumps(rec, ensure_ascii=False))
    if action == "other":
        telegram_bot.notify_staff_wait(client, f"✍️ Вопрос по фото: «{rec.get('q') or 'есть такой?'}» — "
                                               "ответьте клиенту сами (в чате магазина).")
        return "Ответьте клиенту сами — в чате магазина. Клиент в «🙋 Ждут сотрудника»."
    with _client_locks[client]:
        city = db.get_city(client)
        photos = []
        chosen = db.get_setting(f"chosen:{client}") or ""
        in_progress = not db.get_setting(f"ocheck:{client}") and not db.get_setting(f"active_order:{client}")
        if rec.get("replacement"):
            if (db.get_setting(f"replacement_check:{client}") != str(qid)
                    or chosen != rec.get("item") or not in_progress):
                return "Клиент уже изменил выбор."
            db.del_setting(f"replacement_check:{client}")
        if action == "ok" and rec.get("card"):
            text = "Такая открытка есть 🌸 Добавим?"
        elif action == "ok" and rec.get("item"):
            # Букет из каталога есть — подтверждаем и продолжаем (или уже ждём итог/заявку).
            text = f"Флорист подтвердила: {rec.get('title') or 'букет'} есть в наличии 🌸"
            lq = db.get_setting(f"lastq:{client}") or ""
            if in_progress and chosen == rec["item"] and lq and lq != brain.ALMOST_DONE_Q and not rec.get("replacement"):
                text += f"\n\n{lq}"
        elif action == "ok":
            # Букет с фото есть — он и есть выбранный букет: оформляем его (цену в заявке подтвердит флорист).
            n = rec.get("n") or 0
            if in_progress:
                db.set_setting(f"chosen:{client}", f"photo:{qid}")
                db.set_setting(f"photo_item:{client}", f"Букет как на фото клиента{f' (фото {n})' if n else ''}")
            nq = brain._next_question([m["content"] for m in db.history(client) if m["role"] == "user"],
                                      city, brain._known_order(client)) if in_progress else ""
            text = f"Флорист подтвердила: букет{f' с фото {n}' if n else ''} есть в наличии 🌸"
            if nq and nq != brain.ALMOST_DONE_Q:
                db.set_setting(f"lastq:{client}", nq)
                text += f" {nq}"
        else:
            offer = ""
            if not rec.get("card") and in_progress and chosen in ("", rec.get("item"), f"photo:{qid}"):
                offer = _offer_replacements(client, {rec.get("item")}, unavailable=rec.get("unavailable", []))
            if chosen in (rec.get("item"), f"photo:{qid}"):
                db.del_setting(f"chosen:{client}")
                db.del_setting(f"photo_item:{client}")
            closed = brain.shops_closed_now(city)
            what = "такой открытки" if rec.get("card") else "этого букета"
            text = (f"К сожалению, {what} сейчас нет в наличии 😔 Флорист напишет вам "
                    + (f"{brain.opening_text(city)}, когда откроется магазин," if closed else "в ближайшие минуты")
                    + " и подберёт замену 🌸")
            text = offer or text
            _send_text(client, text)
            db.add_message(client, "assistant", text)
            draft = offer and json.loads(db.get_setting(f"replacement:{client}") or "{}").get("draft_codes")
            if draft:
                db.clear_pending_order(client)
                for field in ("lastq", "summary_sent", "summary_display", "summary_previous"):
                    db.del_setting(f"{field}:{client}")
            else:
                db.pause(client, config.HUMAN_PAUSE_HOURS)
            notice = "Показаны варианты замены." if offer else f"❌ Нет в наличии: {rec.get('title') or what}"
            telegram_bot.notify_staff_wait(client, notice, stock_reminder=True)
            if draft:
                return "Показаны варианты замены. После выбора пришлю фото на проверку."
            if offer:
                return "Варианты замены отправлены."
            return "Клиенту написали, что флорист подберёт замену. Бот молчит — напишите клиенту."
        _send_text(client, text)
        if len(photos) >= 2 and not client.startswith("ig:"):
            _send_album(client, photos)
        else:
            for it in photos:
                _send_photo(client, it)
        db.add_message(client, "assistant", text)
    return "Клиенту отправлено."


def on_resume(client):
    """«🤖 Вернуть бота»: флорист закончил(а) — бот снова ведёт клиента с того места, где остановились:
    если заказ в процессе — сам задаёт следующий недостающий вопрос; если нет — просто ждёт клиента."""
    with _client_locks[client]:
        q = po.current(client)
        if q and q.get("manual"):
            return photo_flow.resume(q, _send_text)
        db.resume(client)
        db.del_setting(f"replacement:{client}")
        db.del_setting(f"complaint:{client}")
        db.del_setting(f"lastq:{client}")
        # Флорист нажала «нет в наличии», но клиенту так и не написала — бот сам предлагает выход (Абдулла 18.11):
        # показать другие варианты или пусть флорист подберёт замену.
        hist = db.history(client, 12)
        k = max([i for i, m in enumerate(hist) if m["role"] == "assistant" and "сейчас нет в наличии" in m["content"]] or [-1])
        if k >= 0 and not any(m["role"] == "assistant" and m["content"].startswith("(флорист)") for m in hist[k + 1:]):
            text = ("Я снова на связи 🌸 Этого букета, к сожалению, нет. Как вам удобнее?\n"
                    "1 — покажу другие похожие варианты (фото)\n"
                    "2 — флорист сама подберёт замену и напишет вам\n"
                    "Ответьте цифрой 🌸")
            db.set_setting(f"resumeq:{client}", "1")
            _send_text(client, text)
            db.add_message(client, "assistant", text)
            return "🤖 Бот снова ведёт клиента — спросил: показать другие варианты или подберёт флорист."
        in_order = bool(db.get_setting(f"chosen:{client}") or db.get_setting(f"draft:{client}")
                        or db.get_pending_order(client)) and not db.get_setting(f"ocheck:{client}")
        if not in_order:
            return "🤖 Бот снова ведёт клиента — ответит на следующее сообщение."
        city = db.get_city(client)
        nq = brain._next_question([m["content"] for m in db.history(client) if m["role"] == "user"],
                                  city, brain._known_order(client))
        if not nq or nq == brain.ALMOST_DONE_Q:
            return "🤖 Бот снова ведёт клиента — ответит на следующее сообщение."
        db.set_setting(f"lastq:{client}", nq)
        text = f"Продолжим оформление 🌸 {nq}"
        _send_text(client, text)
        db.add_message(client, "assistant", text)
        return "🤖 Бот снова ведёт клиента и продолжил оформление."


def _handle_client_photos(client, image_urls, caption=""):
    """Инстаграм: фото клиента — так же, как в Telegram (копим, ждём слова, потом флористу с кнопками)."""
    for i, url in enumerate(image_urls):
        on_client_photo(client, url, caption if i == 0 else "")


def _handle_instagram(payload):
    for ev in instagram.parse_events(payload):
        client = f"ig:{ev['client']}"
        if ev["type"] == "staff_reply":
            db.pause(client, config.HUMAN_PAUSE_HOURS)
            telegram_bot.staff_answered(client)    # флорист ответил(а) в Директе — отметка «Ответил(а)»
            continue
        if ev.get("image_urls"):
            # Фото букета отдаём флористу; остальной текст (если был) идёт отдельным сообщением.
            _handle_client_photos(client, ev["image_urls"], ev.get("text", ""))
            continue
        text = ev["text"]
        other = [a for a in ev["attachments"] if a != "image"]
        if other:
            note = {"audio": "голосовое сообщение", "video": "видео"}
            kinds = ", ".join(note.get(a, a or "вложение") for a in other)
            text = (text + f"\n[Клиент прислал: {kinds}. Ты пока не можешь их открыть — "
                           f"вежливо попроси описать словами.]").strip()
        if text:
            deliver_debounced(client, text)


# ---------- Адреса сервера ----------

@app.get("/webhook")
def webhook_verify():
    """Инстаграм проверяет наш адрес при подключении."""
    if (request.args.get("hub.mode") == "subscribe"
            and request.args.get("hub.verify_token") == config.IG_VERIFY_TOKEN):
        return request.args.get("hub.challenge", "")
    abort(403)


@app.post("/webhook")
def webhook_receive():
    body = request.get_data()
    if not instagram.signature_ok(body, request.headers.get("X-Hub-Signature-256")):
        abort(403)
    payload = json.loads(body or b"{}")
    threading.Thread(target=_handle_instagram, args=(payload,), daemon=True).start()
    return "ok"


@app.get("/img/<code>.jpg")
def image(code):
    item = catalog.get(code)
    if not item or not item["images"]:
        abort(404)
    return Response(images.jpeg_bytes(item["images"][0]), mimetype="image/jpeg")


# Предпросмотр сайтов-проектов, которые лежат в репозитории отдельными папками (к боту не относятся).
# Открываются по адресу /preview/<папка>/ — так сайт можно смотреть до переезда на свой хостинг.
PREVIEW_SITES = {"gradosfera", "gradosfera-demo", "gk-tour", "tour2"}   # gk-tour — черновик 3D-модели; tour2 — заставка тура ЖК для планшетов офиса (не для сайта)
# демо-копия gradosfera-demo удалена 17.11 — её адрес ведёт на gradosfera.com
PREVIEW_FALLBACK = {}
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@app.get("/preview/<site>")
def preview_root(site):
    if site not in PREVIEW_SITES:
        abort(404)
    return redirect(f"/preview/{site}/", code=301)


@app.get("/preview/<site>/")
@app.get("/preview/<site>/<path:path>")
def preview(site, path="index.html"):
    if site not in PREVIEW_SITES:
        abort(404)
    if site == "gradosfera-demo":
        # старая демо-копия (с репортёром и пр.) больше не нужна — всё уже на настоящем сайте
        return redirect("https://gradosfera.com/", code=301)
    folder = os.path.join(_REPO_ROOT, site)
    if site in PREVIEW_FALLBACK and not os.path.isfile(os.path.join(folder, path)):
        folder = os.path.join(_REPO_ROOT, PREVIEW_FALLBACK[site])
    resp = send_from_directory(folder, path)
    resp.headers["X-Robots-Tag"] = "noindex"   # предпросмотр не должен попадать в поиск
    if site == "tour2" and re.search(r"\.(mp4|jpg)$", path):
        # тур на gradosfera.com/tour2/ берёт тяжёлые видео и панорамы отсюда (хостинг сайта не нагружается);
        # у файлов в ссылке номер версии — можно кэшировать надолго
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


# Проверка «включён ли VPN» для тура ЖК. Браузер сам не знает про VPN, поэтому сравниваем две вещи:
# в какой стране интернет-адрес посетителя (официальные списки пяти регистраторов адресов, раз в неделю, в фоне)
# и какое время стоит на телефоне. Время телефона не из этой страны (или телефон в России, а адрес не российский) —
# почти наверняка VPN, и тур предупреждает, что видео будут грузиться медленно.
_GEO = {"v4s": [], "v4e": [], "v4c": "", "v6s": [], "v6e": [], "v6c": "", "t": 0.0, "busy": False}
_GEO_CACHE = os.path.join(os.path.dirname(os.path.abspath(config.DB_PATH)) or ".", "geo_ip.cache.txt")
_GEO_SRC = [
    "https://ftp.ripe.net/pub/stats/ripencc/delegated-ripencc-latest",
    "https://ftp.arin.net/pub/stats/arin/delegated-arin-extended-latest",
    "https://ftp.apnic.net/stats/apnic/delegated-apnic-latest",
    "https://ftp.lacnic.net/pub/stats/lacnic/delegated-lacnic-latest",
    "https://ftp.afrinic.net/pub/stats/afrinic/delegated-afrinic-latest",
]
_TZ_OFF = {"day": "", "cc": {}}


def _geo_load():
    import ipaddress
    import urllib.request
    try:
        txt = ""
        if os.path.isfile(_GEO_CACHE) and time.time() - os.path.getmtime(_GEO_CACHE) < 7 * 86400:
            txt = open(_GEO_CACHE, encoding="utf-8").read()
        else:
            out = []
            for u in _GEO_SRC:
                try:
                    raw = urllib.request.urlopen(u, timeout=90).read().decode("ascii", "ignore")
                except Exception as e:
                    log.warning("geo-ip %s: %s", u, e)
                    continue
                for l in raw.splitlines():
                    f = l.split("|")
                    if len(f) >= 7 and len(f[1]) == 2 and f[2] in ("ipv4", "ipv6") and f[6].startswith(("allocated", "assigned")):
                        out.append("|".join(f[1:5]))
            txt = "\n".join(out)
            if len(out) > 100000:   # все пять списков (иначе не кэшируем — завтра попробуем снова)
                open(_GEO_CACHE, "w", encoding="utf-8").write(txt)
        v4, v6 = [], []
        for l in txt.splitlines():
            cc, kind, start, n = l.split("|")
            if kind == "ipv4":
                x = int(ipaddress.IPv4Address(start))
                v4.append((x, x + int(n) - 1, cc))
            else:
                net = ipaddress.IPv6Network(f"{start}/{n}", strict=False)
                v6.append((int(net.network_address), int(net.broadcast_address), cc))
        del txt
        if v4:
            from array import array

            def merged(lst):                  # соседние куски одной страны — в один (памяти нужно в разы меньше)
                lst.sort(); out = []
                for x in lst:
                    if out and out[-1][2] == x[2] and x[0] <= out[-1][1] + 1:
                        out[-1][1] = max(out[-1][1], x[1])
                    else:
                        out.append([x[0], x[1], x[2]])
                return out
            m4, m6 = merged(v4), merged(v6)
            del v4, v6
            _GEO.update(v4s=array("I", (x[0] for x in m4)), v4e=array("I", (x[1] for x in m4)), v4c="".join(x[2] for x in m4),
                        v6s=[x[0] for x in m6], v6e=[x[1] for x in m6], v6c="".join(x[2] for x in m6), t=time.time())
    except Exception as e:  # нет сети до регистраторов — просто не предупреждаем
        log.warning("geo-ip list: %s", e)
    finally:
        _GEO["busy"] = False


def _geo_cc(ip):
    import bisect
    import ipaddress
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return None
    if not a.is_global:
        return None
    k = "v4" if a.version == 4 else "v6"
    st, en, cc = _GEO[k + "s"], _GEO[k + "e"], _GEO[k + "c"]
    n = int(a)
    i = bisect.bisect_right(st, n) - 1
    return cc[2 * i:2 * i + 2] if i >= 0 and n <= en[i] else None


def _cc_offsets(cc):
    """Какие сдвиги времени от UTC (в минутах, на сегодня) бывают в этой стране."""
    import zoneinfo
    day = time.strftime("%Y-%m-%d")
    if _TZ_OFF["day"] != day:
        m = {}
        now = datetime.datetime.now(datetime.timezone.utc)
        for f in ("/usr/share/zoneinfo/zone.tab",):
            try:
                for l in open(f, encoding="utf-8"):
                    if l.startswith("#"):
                        continue
                    p = l.split("\t")
                    try:
                        o = now.astimezone(zoneinfo.ZoneInfo(p[2].strip())).utcoffset()
                        m.setdefault(p[0], set()).add(int(o.total_seconds() // 60))
                    except Exception:
                        pass
            except OSError:
                pass
        _TZ_OFF.update(day=day, cc={k: sorted(v) for k, v in m.items()})
    return _TZ_OFF["cc"].get(cc, [])


_STARTED = time.time()


@app.get("/api/health-log")
def health_log():
    """Когда сторож (deploy/update.sh) сам перезапускал бота: время, память, диск. Переписок и ключей тут нет."""
    try:
        txt = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "health.log"), encoding="utf-8").read()
    except OSError:
        txt = "перезапусков сторожем не было\n"
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        txt += "\nключ сервера для репозитория тура (публичный): " + open(os.path.join(root, "tour-key.pub"), encoding="utf-8").read().strip()
    except OSError:
        pass
    try:
        live = os.path.realpath("/opt/nk-tour-live")
        ver = ""
        if os.path.isdir(os.path.join(live, ".git")):
            ver = subprocess.run(["git", "-C", live, "log", "-1", "--format=%h %ci"], capture_output=True, text=True, timeout=5).stdout.strip()
        txt += f"\nтур отдаётся из: {live} {ver}"
    except Exception:
        pass
    up = int(time.time() - _STARTED)
    r = Response(f"бот работает {up // 3600} ч {up % 3600 // 60} мин\n\n" + txt, mimetype="text/plain; charset=utf-8")
    r.headers["Access-Control-Allow-Origin"] = "*"
    r.headers["Cache-Control"] = "no-store"
    return r


@app.get("/api/ru-ip")
def ru_ip():
    if (not _GEO["v4s"] or time.time() - _GEO["t"] > 7 * 86400) and not _GEO["busy"]:
        _GEO["busy"] = True
        threading.Thread(target=_geo_load, daemon=True).start()
    cc = _geo_cc(request.remote_addr or "")   # настоящий адрес посетителя (waitress берёт его у Caddy)
    body = {"ru": None if cc is None else cc == "RU", "cc": cc, "offs": _cc_offsets(cc) if cc else []}
    resp = Response(json.dumps(body), mimetype="application/json")
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Cache-Control"] = "no-store"
    return resp


# Реле для сайта ЖК «Новый Квартал»: российский хостинг иногда не может достучаться до api.telegram.org,
# тогда его бот (gk-lib.php) шлёт запрос сюда, а сервер бота пересылает его в Telegram.
# Пропускаются только вызовы Bot API (бот/метод по шаблону), ответ Telegram возвращается как есть.
_TG_RELAY_PATH = re.compile(r"^bot\d{6,12}:[A-Za-z0-9_-]{30,}/[A-Za-z]{3,40}$")


@app.post("/tg-relay/<path:path>")
def tg_relay(path):
    if not _TG_RELAY_PATH.match(path):
        abort(404)
    import urllib.request
    body = request.get_data(cache=False)[:65536]
    req = urllib.request.Request("https://api.telegram.org/" + path, data=body or b"{}",
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return Response(r.read(), status=r.status, mimetype="application/json")
    except urllib.error.HTTPError as e:   # Telegram ответил ошибкой (неверный токен и т.п.) — отдаём как есть
        return Response(e.read(), status=e.code, mimetype="application/json")
    except Exception as e:
        log.warning("tg-relay: %s", e)
        return Response(json.dumps({"ok": False, "description": "relay error"}), status=502, mimetype="application/json")


# Обратное реле: Telegram не всегда достукивается до российского хостинга сайта ЖК напрямую («Connection timed out»),
# поэтому вебхук бота ЖК указывает сюда, а этот сервер пересылает сообщение на gradosfera.com/gk-bot.php.
# Telegram получает ответ сразу; пересылка — в фоне, с тремя попытками. Секретный заголовок передаётся как есть (проверяет его gk-bot.php).
@app.post("/tg-hook/gk")
def tg_hook_gk():
    body = request.get_data(cache=False)[:262144]
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not secret or not body:
        abort(403)

    def forward():
        import urllib.request
        for attempt in range(3):
            try:
                req = urllib.request.Request("https://gradosfera.com/gk-bot.php", data=body, method="POST",
                                             headers={"Content-Type": "application/json", "X-Telegram-Bot-Api-Secret-Token": secret})
                with urllib.request.urlopen(req, timeout=30) as r:
                    r.read()
                return
            except Exception as e:
                log.warning("tg-hook gk, попытка %s: %s", attempt + 1, e)
                time.sleep(2 + attempt * 3)

    threading.Thread(target=forward, daemon=True).start()
    return Response("ok", status=200)


@app.get("/qa")
def qa_page():
    """Живая страница тайного покупателя (только тестовые разговоры — настоящих клиентов там нет)."""
    return send_from_directory(os.path.join(_REPO_ROOT, "tools"), "qa_page.html", max_age=0)


@app.post("/qa/start")
def qa_start_btn():
    if not qa_key() or request.args.get("key") != qa_key():
        abort(403)
    return {"ok": qa_start(), "running": _qa_lock.locked()}


@app.post("/qa/stop")
def qa_stop_btn():
    if not qa_key() or request.args.get("key") != qa_key():
        abort(403)
    return {"ok": qa_stop(), "running": _qa_lock.locked()}


# ---------- «Офис агента»: красивый экран для Telegram (Mini App) — что делает ИИ-агент, можно спросить его ----------

def _agent_log():
    try:
        with open(os.path.join(_REPO_ROOT, "tools", "agent_log.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"base": {}, "fixes": []}


def agent_state():
    """Всё для экрана агента: идёт ли проверка, что он делает сейчас, счётчики, последние правки."""
    log_ = _agent_log()
    try:
        with open(os.path.join(QA_DIR, "live.json"), encoding="utf-8") as f:
            live = json.load(f)
    except (OSError, ValueError):
        live = {}
    try:
        with open(os.path.join(QA_DIR, "stats.json"), encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        st = {}
    base = log_.get("base") or {}
    dialog = [d for d in (live.get("dialog") or []) if d[0] in ("client", "bot")][-8:]
    runs = live.get("runs") or []
    return {
        "running": _qa_lock.locked(),
        "title": live.get("title", ""),
        "dialog": dialog,
        "chats": base.get("chats", 0) + st.get("chats", 0),
        "orders": base.get("orders", 0) + st.get("orders", 0),
        "found": base.get("found", 0) + st.get("found", 0),
        "fixed": len(log_.get("fixes") or []),
        "fixes": [x["t"] for x in (log_.get("fixes") or [])[:12]],
        "recent": [{"title": r["title"], "order": r["order"], "problems": len(r["problems"])} for r in runs[-6:]][::-1],
        "version": VERSION.split(" ")[0],
        "calls": (live.get("usage") or {}).get("calls", 0),
    }


AGENT_QUICK = {
    "status": "Как идёт работа?",
    "now": "Что делаешь сейчас?",
    "fixes": "Что ты исправил?",
    "cost": "Сколько это стоит?",
}


def agent_answer(q):
    """Ответ агента: на быстрые вопросы — по живым данным (без ИИ), на свободный — коротко через ИИ."""
    s = agent_state()
    key = next((k for k, v in AGENT_QUICK.items() if v == q), None)
    work = "🟢 Сейчас работаю — переписываюсь с тестовыми клиентами." if s["running"] else "⏸ Сейчас отдыхаю — проверка остановлена."
    if key == "status" or (not key and re.search(r"как\s+(?:идёт|идет|дела|успехи)|статус", q or "", re.I)):
        return (f"{work}\nВсего проверил {s['chats']} чатов как «тайный покупатель», до флориста дошло {s['orders']} заявок. "
                f"Нашёл проблемы {s['found']} раз и исправил {s['fixed']} ошибок в боте. Версия бота: {s['version']}.")
    if key == "now":
        if not s["running"]:
            return f"{work} Нажмите «Старт» в боте (/qa) — и я снова начну проверять."
        last = s["dialog"][-1][1][:160] if s["dialog"] else "начинаю новый разговор"
        return f"Играю клиента «{s['title']}». Последнее сообщение в чате: «{last}»"
    if key == "fixes":
        return "Последние исправления:\n" + "\n".join(f"✅ {t}" for t in s["fixes"][:6])
    if key == "cost":
        return ("Один тестовый чат стоит примерно 50–80 ₽ (ИИ Яндекса отвечает как живому клиенту). "
                "Час проверки — около 1000 ₽, после часа я сам останавливаюсь, чтобы не тратить лишнее.")
    try:
        ctx = (f"Ты — ИИ-агент, который тестирует и чинит бота цветочного магазина: сам играет разных клиентов, "
               f"находит ошибки и исправляет. Данные: проверено чатов {s['chats']}, заявок дошло {s['orders']}, "
               f"проблем найдено {s['found']}, исправлено {s['fixed']}, сейчас {'работаешь' if s['running'] else 'отдыхаешь'}. "
               f"Последние правки: {'; '.join(s['fixes'][:6])}. Отвечай по-русски, коротко (2–3 предложения), бодро, "
               "от первого лица, без выдумок.")
        return llm.complete(ctx, [{"role": "user", "content": (q or "")[:300]}], attempts=2).strip()[:700]
    except Exception:
        return "Сейчас не могу ответить — попробуйте быстрый вопрос кнопкой 🙂"


@app.get("/agent")
def agent_page():
    return send_from_directory(os.path.join(_REPO_ROOT, "tools"), "agent_page.html", max_age=0)


@app.get("/agent/state.json")
def agent_state_json():
    return Response(json.dumps(agent_state(), ensure_ascii=False), mimetype="application/json",
                    headers={"Cache-Control": "no-store"})


@app.post("/agent/ask")
def agent_ask():
    data = request.get_json(silent=True) or {}
    q = str(data.get("q") or "")[:300]
    if q not in AGENT_QUICK.values() and (not qa_key() or request.args.get("key") != qa_key()):
        return {"a": "Свободные вопросы — только владельцу. Нажмите быстрый вопрос 🙂"}
    return {"a": agent_answer(q)}


def agent_link():
    base = config.PUBLIC_BASE_URL or "https://186-246-61-173.sslip.io"
    return f"{base}/agent?key={qa_key()}"


@app.get("/qa/live.json")
def qa_live():
    path = os.path.join(QA_DIR, "live.json")
    if not os.path.exists(path):
        abort(404)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        abort(404)
    # «Идёт» — по-настоящему (процесс жив), а не по файлу: после перезапуска бота файл мог остаться «running».
    data["running"] = _qa_lock.locked()
    return Response(json.dumps(data, ensure_ascii=False), mimetype="application/json",
                    headers={"Cache-Control": "no-store"})


@app.get("/qa/dialogs.txt")
def qa_dialogs():
    if not os.path.exists(os.path.join(QA_DIR, "dialogs.txt")):
        abort(404)
    return send_from_directory(QA_DIR, "dialogs.txt", max_age=0, mimetype="text/plain; charset=utf-8")


@app.get("/")
def health():
    by_city = ", ".join(f"{name}: {len(c.by_code)}" for name, c in catalog.by_city.items())
    by_city += " | " + ", ".join(f"{name}: {'проверка' if c.stale else 'обновлено'} ({c.failed_sections} ошибок)" for name,c in catalog.by_city.items())
    by_city += f" | Очередь Telegram: {len(db.settings_like('outbox:%'))}"
    by_city += " | Фото роз: " + ", ".join(
        f"{city} {sum(bool(images.cached_rose(it)) for it in items)}/{len(items)}"
        for city in catalog.city_names for items in [_rose_items(city)])
    diag = "".join(f"\n{k}: {v}" for k, v in llm.DIAG.items())
    lab = f"\nЛаборатория Даны без ИИ: {offline_lab.status()}" if sys.platform == "linux" else ""
    return f"Бот работает. Версия: {VERSION}\nТоваров в каталоге — {by_city}{diag}{lab}"


def _disable_windows_quick_edit():
    """В Windows щелчок по чёрному окну ставит программу на паузу (режим «Выделить»). Отключаем это."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)  # ввод консоли
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            ENABLE_QUICK_EDIT_MODE, ENABLE_EXTENDED_FLAGS = 0x0040, 0x0080
            kernel32.SetConsoleMode(handle, (mode.value & ~ENABLE_QUICK_EDIT_MODE) | ENABLE_EXTENDED_FLAGS)
    except Exception:
        log.warning("Не удалось отключить паузу от щелчка мышкой — не щёлкайте по окну бота")


def _on_budget(level, d):
    """Расход ИИ за день дошёл до 70% / 100% лимита — пишем владельцу (QA_REPORT_TO) и флористам при 100%."""
    to = config.QA_REPORT_TO
    if level >= 100:
        msg = (f"⛔️ Дневной лимит на ИИ исчерпан: ~{d['rub']:.0f} ₽ из {config.LLM_DAY_RUB:g} ₽ "
               f"(из них проверки ~{d.get('qa_rub', 0):.0f} ₽). До полуночи бот не обращается к ИИ — "
               "клиентов передаёт флористам. Поднять лимит: LLM_DAY_RUB в .env на сервере.")
    else:
        msg = (f"⚠️ Расход на ИИ сегодня ~{d['rub']:.0f} ₽ — это 70% дневного лимита {config.LLM_DAY_RUB:g} ₽ "
               f"(проверки ~{d.get('qa_rub', 0):.0f} ₽).")
    if to:
        telegram_bot.send(to, msg)


llm.on_budget = _on_budget


def shield_text():
    """🛡 «Щит» — сводка защиты расходов на ИИ (только владельцу: /щит, /shield)."""
    d = llm.spend_today()
    lim, night_lim = config.LLM_DAY_RUB, config.LLM_NIGHT_RUB
    rub = d.get("rub", 0)
    pct = min(100, round(100 * rub / lim)) if lim else 0
    bar = "🟩" * (pct // 10) + "⬜️" * (10 - pct // 10)
    state = ("⛔️ Лимит месяца исчерпан — до 1-го числа клиентов ведут флористы" if llm.spend_month(d) >= config.LLM_MONTH_RUB else
             "⛔️ Лимит дня исчерпан — до полуночи клиентов ведут флористы" if rub >= lim else
             "⛔️ Ночной лимит исчерпан — до 07:00 клиентов ведут флористы" if llm._night() and d.get("night_rub", 0) >= night_lim
             else "✅ Работает, всё в норме")
    today = datetime.datetime.now(brain._MSK).strftime("%Y-%m-%d")
    calls = sorted(((k.split(":")[1] + ":" + k.split(":")[2], int(v or 0)) for k, v in db.settings_like(f"aicalls:%:{today}")),
                   key=lambda x: -x[1])
    stopped = [c for c, n in calls if n > config.AI_REPLIES_PER_CLIENT]
    top = "\n".join(f"   • {_label(c)} — {n}" for c, n in calls[:3]) or "   • пока никого"
    prev = d.get("prev") or {}
    lines = [
        "🛡 Щит — защита расходов на ИИ",
        state,
        "",
        f"💰 Сегодня: ~{rub:.0f} ₽ из {lim:g} ₽ ({pct}%)",
        bar,
        f"🌙 Ночью (23–07): ~{d.get('night_rub', 0):.0f} ₽ из {night_lim:g} ₽",
        f"📅 За месяц: ~{llm.spend_month(d):.0f} ₽ из {config.LLM_MONTH_RUB:g} ₽",
        f"🕵️ Проверки: {'включены, ~' + format(d.get('qa_rub', 0), '.0f') + ' ₽ из ' + format(config.QA_DAY_RUB, 'g') + ' ₽' if config.QA_ENABLED else 'выключены'}",
    ]
    if prev.get("date"):
        lines.append(f"📅 Вчера ({prev['date'][8:10]}.{prev['date'][5:7]}): ~{prev.get('rub', 0):.0f} ₽")
    lines += [
        "",
        "🚧 Правила защиты:",
        f"• день — не больше {lim:g} ₽, ночью — {night_lim:g} ₽",
        f"• одному клиенту — до {config.AI_REPLIES_PER_CLIENT} ответов ИИ в сутки без заказа, дальше флорист",
        f"• длинные сообщения обрезаются до {config.MAX_INCOMING_CHARS} знаков",
        "• на 70% лимита — предупреждение вам",
        "",
        f"👥 Сегодня ИИ отвечал клиентам: {len(calls)}, остановлено лимитом: {len(stopped)}",
        "Больше всего ответов ИИ:",
        top,
        "",
        "ℹ️ Сумма примерная (по токенам). Точно — в «Детализации» Яндекса.",
    ]
    return "\n".join(lines)


def _rose_items(city):
    return [it for it in brain._piece_flowers(city,"роза",limit=None)
            if brain.ROSE_WORD_RE.search(it["title"]) and it["price"]>0]


def _warm_roses():
    try:
        # Чередуем города и ценовые категории, чтобы первый альбом был готов быстрее.
        queues = []
        for city in catalog.city_names:
            items = _rose_items(city)
            first = brain._mixed_prices(items)
            queues.append(first+[it for it in items if it not in first])
        images.warm_roses([q[i] for i in range(max(map(len,queues),default=0)) for q in queues if i<len(q)])
    except Exception:
        log.exception("Не удалось подготовить фото роз")


def _initial_catalog():
    catalog.refresh()
    _warm_roses()


def _catalog_watch_loop():
    """Каталог пустой (сайт магазина не ответил при запуске, например после перезагрузки сервера) —
    пробуем снова каждые 2 минуты, не дожидаясь первого клиента. Плюс плановое обновление раз в час."""
    while True:
        time.sleep(120)
        try:
            if any(not c.by_code for c in catalog.by_city.values()):
                log.info("Каталог пустой в каком-то городе — загружаю заново")
                catalog.refresh()
            else:
                catalog.ensure_fresh()
            _warm_roses()
        except Exception as e:
            log.warning("Каталог: повторная загрузка не удалась: %s", e)


def main():
    _disable_windows_quick_edit()
    # каталог грузим в фоне: раньше сервер ждал его 3–4 минуты после каждого обновления, и тур (панорамы, видео) это время не открывался
    threading.Thread(target=telegram_bot.retry_orders, daemon=True).start()
    threading.Thread(target=_initial_catalog, daemon=True).start()
    threading.Thread(target=_daily_loop, daemon=True).start()
    threading.Thread(target=_catalog_watch_loop, daemon=True).start()
    threading.Thread(target=qa_resume_after_restart, daemon=True).start()
    if sys.platform == "linux":
        threading.Thread(target=offline_lab.run_hourly, name="offline-lab", daemon=True).start()
    telegram_bot.start(deliver_debounced, on_check, on_bouquet=on_bouquet, on_photo=on_client_photo, on_photo_button=on_photo_button, on_more=on_more,
                       on_pay=on_pay, on_report=on_report, on_show=on_show, on_cards=on_cards, counts=staff_counts, on_delivered=on_delivered,
                       on_fare=lambda cq: delivery_quote.handle(cq, _client_locks, _send_text, _resume_total_search),
                       on_question=on_question, on_resume=on_resume, on_qa=on_qa, on_shield=shield_text,
                       agent_link=agent_link)
    log.info("Сервер запущен на порту %s", config.PORT)
    serve(app, host="0.0.0.0", port=config.PORT, threads=8,
          trusted_proxy="127.0.0.1", trusted_proxy_count=1, trusted_proxy_headers="x-forwarded-for")   # Caddy перед ботом: настоящий адрес посетителя


if __name__ == "__main__":
    main()
