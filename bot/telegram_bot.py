"""Telegram — «пульт» для сотрудников. Клиенты сюда не попадают.

Чужим людям бот отвечает только их ID (нужен, чтобы добавить сотрудника) и больше ничего.

Что умеет сотрудник:
- получать заказы и вопросы от бота;
- ответить на вопрос: нажать «Ответить» на сообщении бота и написать текст — бот передаст его клиенту;
- /pause (ответом на сообщение) — бот замолкает с этим клиентом, пишет сотрудник;
  /resume — бот снова отвечает этому клиенту;
- /test — режим проверки: сотрудник сам пишет боту как клиент (без Инстаграма). /test ещё раз — выключить.
"""
import json
from concurrent.futures import ThreadPoolExecutor, as_completed, wait
import logging
import re
import threading
import time

import requests

from . import config, db, images, llm, speech
from .catalog import catalog

log = logging.getLogger(__name__)

API = "https://api.telegram.org/bot{token}/{method}"


def call(method, files=None, **params):
    r = requests.post(API.format(token=config.TELEGRAM_TOKEN, method=method),
                      data=params if files else None, json=None if files else params,
                      files=files, timeout=(4, 15) if method == "sendMediaGroup" else 70)
    data = r.json()
    if not data.get("ok"):
        log.warning("Telegram %s: %s", method, data)
    return data.get("result")


def send(chat_id, text, **extra):
    return call("sendMessage", chat_id=chat_id, text=text[:4000], **extra)


STAFF_PHOTO_MARK = "📦 В заказ:"  # подпись фото в карточке заказа для флориста (это не выбор клиента)


def send_photo(chat_id, item, caption=None, link=True, **extra):
    try:
        caption = caption or f"{item['title']} — {item['price']} ₽"
        if images.Image is None:
            # Без pillow фото остаётся в .webp — отдаём Telegram ссылку, он скачает сам
            msg = call("sendPhoto", chat_id=chat_id, photo=item["images"][0], caption=caption, **extra)
        else:
            data = images.jpeg_bytes(item["images"][0])
            msg = call("sendPhoto", files={"photo": ("photo.jpg", data, "image/jpeg")},
                       chat_id=chat_id, caption=caption, **extra)
        if msg and link:
            db.link_photo(chat_id, msg["message_id"], item["code"])  # запоминаем: это фото = этот букет
        return msg
    except Exception as e:
        log.warning("Не удалось отправить фото %s: %s", item["code"], e)


# ---------- Отправка КЛИЕНТУ (tgb — бизнес-аккаунт @na_romashkee, tg — тестовый режим) ----------

def _biz_conn_id():
    """id бизнес-подключения Telegram — чтобы бот отвечал от имени аккаунта магазина."""
    return db.get_setting("biz_conn_id")


def _client_label(client):
    kind, cid = client.split(":", 1)
    return {"tgb": f"клиент Telegram {cid}", "tg": f"🧪 тест (Telegram {cid})",
            "ig": f"Инстаграм-клиент {cid}"}.get(kind, cid)


def typing(client):
    """Показать клиенту «печатает…» (около 5 секунд)."""
    kind, cid = client.split(":", 1)
    if kind not in ("tg", "tgb"):
        return
    conn = _biz_conn_id() if kind == "tgb" else None
    call("sendChatAction", chat_id=cid, action="typing", **({"business_connection_id": conn} if conn else {}))


def send_client(client, text):
    """Сообщение клиенту. tgb — через бизнес-аккаунт магазина, tg — обычная отправка (тест)."""
    kind, cid = client.split(":", 1)
    if kind != "tgb":
        return all(send(cid, text[i:i + 4000]) for i in range(0, max(1, len(text)), 4000))
    conn = _biz_conn_id()
    extra = {"business_connection_id": conn} if conn else {}
    for i in range(0, max(len(text), 1), 4000):
        msg = call("sendMessage", chat_id=cid, text=text[i:i + 4000] or " ", **extra)
        if not msg:
            return False
        db.remember_sent(f"biz:{cid}:{msg['message_id']}")  # чтобы не принять свой ответ за ответ сотрудника
    return True


def send_client_photo_bytes(client, data, caption):
    """Картинка (байты, например QR-код оплаты) клиенту. Не вышло — отправляем хотя бы текст."""
    kind, cid = client.split(":", 1)
    conn = _biz_conn_id() if kind == "tgb" else None
    extra = {"business_connection_id": conn} if conn else {}
    msg = call("sendPhoto", files={"photo": ("qr.png", data, "image/png")}, chat_id=cid, caption=caption[:1000], **extra)
    if msg and kind == "tgb":
        db.remember_sent(f"biz:{cid}:{msg['message_id']}")
    if not msg:
        send_client(client, caption)


def send_client_photo(client, item):
    kind, cid = client.split(":", 1)
    conn = _biz_conn_id() if kind == "tgb" else None
    extra = {"business_connection_id": conn} if conn else {}
    caption = _with_catalog_description(f"{item['title']} — {item['price']} ₽", item)
    msg = send_photo(cid, item, caption=caption, **extra)
    if msg and kind == "tgb":
        db.remember_sent(f"biz:{cid}:{msg['message_id']}")
    return msg


_album_downloads = ThreadPoolExecutor(max_workers=8, thread_name_prefix="album-images")


def _with_catalog_description(caption, item):
    """Use a short catalog description, never an invented composition."""
    desc = re.sub(r"<[^>]*>", " ", str(item.get("description") or ""))
    desc = " ".join(desc.split())
    if not desc or desc.casefold() == item["title"].casefold():
        return caption[:1000]
    if len(desc) > 160:
        desc = (desc[:159].rsplit(" ", 1)[0] or desc[:159]) + "…"
    return f"{caption}\n{desc}"[:1000]


def _album_caption(item, number):
    if item.get("sizes"):
        rows = []
        for i,v in enumerate(item["sizes"]):
            label = str(number) + chr(ord("А")+i)
            title = re.sub(r"^.*?(?=\d{2,3}\s*(?:см|cm|[-–—]))", "", v["title"], flags=re.I)
            total = ""
            if item.get("rose_count"):
                qty = item["rose_count"]
                amount = f"{qty*v['price']:,}".replace(",", " ")
                total = f" · {qty} шт. — {amount} ₽ без упаковки"
            rows.append(f"{label} · {title} — {v['price']} ₽{total}")
        name = re.split(r"\s+\d{2,3}\s*(?:см|cm|[-–—])",item["title"],1,flags=re.I)[0]
        return f"{number}. {name} · за 1 шт.\n" + "\n".join(rows)
    caption = f"{number}. {item['title']} — {item['price']} ₽"
    qty = item.get("rose_count")
    if qty:
        total = f"{int(item['price']) * qty:,}".replace(",", " ")
        caption += f" за 1 шт.\n{qty} шт. — {total} ₽ без упаковки"
    return _with_catalog_description(caption, item)


def send_client_album(client, items, start=0):
    """Возвращает только подтверждённые Telegram коды, в порядке номеров на фото."""
    kind, cid = client.split(":", 1)
    conn = _biz_conn_id() if kind == "tgb" else None
    extra = {"business_connection_id": conn} if conn else {}
    files, media, batch, sent = {}, [], [], []

    def remember(message, code):
        mid = message["message_id"]
        db.link_photo(cid, mid, code)
        if kind == "tgb":
            db.remember_sent(f"biz:{cid}:{mid}")
        sent.append(code)

    def prepare(item):
        cached = images.cached_rose(item) if images.Image is not None else None
        if cached:
            return cached
        for url in item.get("images", [])[:2]:
            try:
                return images.jpeg_bytes(url) if images.Image is not None else url
            except Exception as exc:
                log.warning("Фото %s: %s", item["code"], type(exc).__name__)
        return None

    # Прогреваем кеш jpeg_bytes параллельно, нумеруем только доступные изображения.
    items = items[:10]
    available = [images.cached_rose(it) if images.Image is not None else None for it in items]
    jobs = { _album_downloads.submit(prepare, it):i for i,it in enumerate(items) if not available[i] }
    done, waiting = wait(jobs, timeout=9)
    for job in waiting:
        job.cancel()
    for job in done:
        available[jobs[job]] = job.result()
    originals = []
    delayed = []
    for item, ready in zip(items, available):
        if not ready:
            delayed.append(item)
            continue
        n = len(batch)
        number = start + n + 1
        if images.Image is not None:
            try:
                data = images.numbered_jpeg_bytes(ready, number)
            except Exception as exc:
                log.warning("Номер фото %s: %s", item["code"], type(exc).__name__)
                data = ready
            files[f"p{n}"] = (f"p{n}.jpg", data, "image/jpeg")
            source = f"attach://p{n}"
        else:
            source = ready
        media.append({"type": "photo", "media": source,
                      "caption": _album_caption(item, number)})
        batch.append(item)
        originals.append(ready)
    msgs = None
    if len(batch) >= 2:
        try:
            msgs = call("sendMediaGroup", chat_id=cid, files=files or None,
                        media=json.dumps(media, ensure_ascii=False) if files else media, **extra)
        except Exception as exc:
            log.warning("Альбом Telegram: %s", type(exc).__name__)
            # Telegram мог уже принять альбом. Не дублируем его по одному после обрыва.
            return sent
    if isinstance(msgs, list) and msgs:
        for msg, item in zip(msgs, batch):
            if not isinstance(msg, dict) or not msg.get("message_id"):
                break
            remember(msg, item["code"])
        if len(sent) < len(batch):
            return sent
    # Если альбом отклонён, отправляем по одному. Не оставляем дыр в нумерации.
    for i, item in enumerate(batch + delayed):
        if i < len(sent):
            continue
        number = start + len(sent) + 1
        caption = _album_caption(item, number)
        try:
            if i >= len(batch):
                # Сайт не отдал файл боту вовремя. Telegram может скачать его напрямую.
                msg = call("sendPhoto", chat_id=cid, photo=item["images"][0], caption=caption, **extra)
            elif files:
                data = files[f"p{i}"][1]
                if len(sent) != i:
                    data = images.numbered_jpeg_bytes(originals[i], number)
                msg = call("sendPhoto", chat_id=cid, files={"photo": ("photo.jpg", data, "image/jpeg")},
                           caption=caption, **extra)
            else:
                msg = call("sendPhoto", chat_id=cid, photo=media[i]["media"], caption=caption, **extra)
        except Exception as exc:
            log.warning("Фото Telegram %s: %s", item["code"], type(exc).__name__)
            continue
        if isinstance(msg, dict) and msg.get("message_id"):
            remember(msg, item["code"])
    return sent


def _remember_copies(sent):
    """Одно и то же сообщение ушло нескольким сотрудникам: запоминаем все копии, чтобы отметка
    («👁 Просмотрено — Маша», «✅ Отмечено…») появилась у ВСЕХ, а не только у того, кто нажал."""
    if len(sent) < 2:
        return
    data = json.dumps([{"c": str(c), "m": m["message_id"], "t": t, "p": p} for c, m, t, p in sent], ensure_ascii=False)
    for c, m, _t, _p in sent:
        db.set_setting(f"copies:{c}:{m['message_id']}", data)


def notify_staff_photo(client, photo, caption, buttons=None, *, require_photo=False):
    """Пересылает фото сотрудникам (photo — ссылка или file_id Telegram), можно с кнопками.
    Ответ сотрудника на это фото уйдёт данному клиенту. Если фото не ушло — шлём хотя бы текст."""
    if not require_photo:
        caption = _with_name(client, caption)
    sent = []
    for chat in staff_chats(client):
        try:
            msg = call("sendPhoto", chat_id=chat, photo=photo, caption=caption[:1000], **_keyboard(buttons or SEEN_BUTTON))
        except (OSError, ValueError):
            if not require_photo:
                raise
            log.warning("Нет подтверждения передачи фото")
            continue
        if require_photo and not msg:
            continue
        is_photo = bool(msg)
        if not msg:
            msg = send(chat, caption + "\n(фото клиента не удалось переслать — посмотрите в переписке)",
                       **_keyboard(buttons))
        if msg:
            if not require_photo:  # цену принимает только ForceReply, произвольный ответ не пересылаем
                db.link_staff_message(chat, msg["message_id"], client)
            sent.append((chat, msg, caption[:1000] if is_photo else msg.get("text") or caption, is_photo))
    _remember_copies(sent)
    return [(c,m["message_id"]) for c,m,_,_ in sent]


_hooks = {}   # обработчики из app: on_photo (фото от клиента), on_check / on_photo_button (кнопки)


def _client_photo(client, msg):
    """Клиент прислал фото. Бот картинок не видит — отдаём в app: там фото копятся, пока клиент не скажет,
    что хочет, и потом уходят флористу с кнопками «есть / нет / другое»."""
    caption = (msg.get("caption") or "").strip()
    file_id = msg["photo"][-1]["file_id"]  # самое крупное фото
    if _hooks.get("on_photo"):
        _hooks["on_photo"](client, file_id, caption)


def staff_city(user_id):
    """Какие заявки получает сотрудник: город магазина, «all» (все) или «off» (не получает). Ставится /city."""
    return db.get_setting(f"staffcity:{user_id}") or "all"


def staff_chats(client=None, *, fixed_city=None):
    """Кому слать заявки/вопросы по клиенту. Каждый сотрудник получает только свой город (/city);
    город клиента неизвестен — получают все. По умолчанию (город не выбран) каждый получает все заявки."""
    if config.TELEGRAM_ORDERS_CHAT:
        return [config.TELEGRAM_ORDERS_CHAT]
    ids = list(config.TELEGRAM_STAFF_IDS)
    for uid in config.temp_staff_ids():
        if uid not in ids:
            ids.append(uid)
    city = fixed_city if fixed_city is not None else (db.get_city(client) if client else None)
    if city not in catalog.city_names:
        city = None
    return [str(i) for i in ids if staff_city(i) != "off" and (not city or staff_city(i) in ("all", city))]


def city_tag(client):
    """«📍 ПЯТИГОРСК» — крупно, чтобы магазин сразу видел, что заявка его."""
    city = db.get_city(client) if client else None
    return f"📍 {city.upper()}" if city else "📍 ГОРОД НЕ УКАЗАН"


def _city_command(chat_id, user_id, text):
    """/city — выбрать, заявки какого города получать: /city 1, /city 2…, /city 0 — все, /city off — не получать."""
    names = list(catalog.city_names)
    arg = text.partition(" ")[2].strip().lower()
    # «/city 5295345349 2» — назначить город ДРУГОМУ сотруднику по его ID (например, телефону магазина).
    m_id = re.match(r"^(\d{6,})\s+(.+)$", arg)
    if m_id:
        user_id, arg = int(m_id.group(1)), m_id.group(2).strip()
    if arg:
        if arg in ("0", "все", "all"):
            val = "all"
        elif arg in ("off", "нет", "-"):
            val = "off"
        elif arg.isdigit() and 1 <= int(arg) <= len(names):
            val = names[int(arg) - 1]
        else:
            val = catalog.match_city(arg)
        if val:
            db.set_setting(f"staffcity:{user_id}", val)
            who = "вам" if not m_id else f"сотруднику {user_id}"
            send(chat_id, {"all": f"✅ Теперь {who} приходят заявки ВСЕХ городов.",
                           "off": f"🔕 Заявки {who} больше не приходят."}.get(val, f"✅ Теперь {who} приходят только заявки: {val.upper()}"))
            return
    cur = staff_city(user_id)
    opts = "\n".join(f"/city {i} — {n}" for i, n in enumerate(names, 1))
    send(chat_id, f"Сейчас вы получаете: {'все города' if cur == 'all' else 'ничего' if cur == 'off' else cur}\n\n"
                  f"Какие заявки получать на этом телефоне?\n{opts}\n/city 0 — все города\n/city off — не получать\n\n"
                  f"Назначить другому: /city ID цифра (например /city 5295345349 2)")


# Под каждым сообщением сотрудникам без своих кнопок — «👁 Просмотрено»: нажали — видно, что уже разобрались.
MORE_BUTTON = [{"text": "💐 Ещё варианты клиенту", "callback_data": "more:x:0"}]
SEEN_BUTTON = [[{"text": "👁 Просмотрено", "callback_data": "seen:x:0"}]]   # «Ещё варианты» убрали (Абдулла)


def quiet_now():
    """Тихие часы (по Москве, с QUIET_FROM до QUIET_TO, по умолчанию 22:00–07:00): сотрудникам всё приходит БЕЗ звука."""
    h = time.gmtime(time.time() + 3 * 3600).tm_hour
    a, b = config.QUIET_FROM, config.QUIET_TO
    return (h >= a or h < b) if a > b else (a <= h < b)


def _keyboard(buttons):
    kb = {"reply_markup": {"inline_keyboard": buttons}} if buttons else {}
    if quiet_now():
        kb["disable_notification"] = True       # ночью — без звука
    return kb


def remember_name(client, user):
    """Как клиент называется в Telegram (имя в профиле + @ник) — чтобы флорист видел, чья заявка/вопрос."""
    name = " ".join(x for x in ((user or {}).get("first_name"), (user or {}).get("last_name")) if x).strip()
    if (user or {}).get("username"):
        name = f"{name} @{user['username']}".strip()
    if name and db.get_setting(f"tgname:{client}") != name:
        db.set_setting(f"tgname:{client}", name)


def client_name(client):
    return db.get_setting(f"tgname:{client}") or ""


def _with_name(client, text):
    """Добавляет «👤 Имя в Telegram» в начало сообщения сотрудникам, если его там ещё нет."""
    name = client_name(client)
    head = city_tag(client) if config.many_cities() and "📍" not in text else ""
    if name and name not in text:
        head = f"{head}\n👤 {name}" if head else f"👤 {name}"
    return f"{head}\n{text}" if head else text


def notify_staff(client, text, buttons=None):
    """Сообщение сотрудникам (buttons — inline-кнопки). Ответ на него уйдёт этому клиенту."""
    text = _with_name(client, text)
    sent = []
    for chat in staff_chats(client):
        msg = send(chat, text, **_keyboard(buttons or SEEN_BUTTON))
        if msg:
            db.link_staff_message(chat, msg["message_id"], client)
            sent.append((chat, msg, text[:4000], False))
    _remember_copies(sent)
    return [(c, m["message_id"]) for c, m, _t, _p in sent]


# Сообщения, где КЛИЕНТ ЖДЁТ ОТВЕТА: кнопка «✅ Ответил(а)». Бот сам проверяет, был ли реальный ответ
# (в чате магазина или ответом через бота): нет ответа — отметиться нельзя; ответили — отметка ставится сама.
ANSWER_BUTTON = [[{"text": "✅ Ответил(а)", "callback_data": "ans:x:0"}]]
# Бот молчит (клиента ведёт флорист) — «🤖 Вернуть бота»: бот снова ведёт клиента с того места, где остановились.
RESUME_BUTTON = [[{"text": "🤖 Вернуть бота", "callback_data": "bot:x:0"}]]


def _chat_url(client):
    """Ссылка «открыть чат с клиентом»: по @нику, а без ника — по id (tg://user?id=…, работает не у всех)."""
    m = re.search(r"@(\w{4,})", client_name(client) or "")
    if m:
        return f"https://t.me/{m.group(1)}"
    kind, _, cid = (client or "").partition(":")
    return f"tg://user?id={cid}" if kind in ("tgb", "tg") and cid.isdigit() else ""


def _answer_buttons(client):
    """«✅ Ответил(а)» + если у клиента есть @ник — кнопка сразу открыть чат с ним."""
    name = client_name(client)
    m = re.search(r"@(\w{4,})", name)
    rows = [[{"text": "💬 Открыть чат с клиентом", "url": f"https://t.me/{m.group(1)}"}]] if m else []
    return rows + ANSWER_BUTTON + RESUME_BUTTON


def notify_staff_wait(client, text, buttons=None, *, question_id=None, stock_reminder=False):
    display = text
    if stock_reminder:
        display = "🔴 КЛИЕНТ ЖДЁТ ОТВЕТА\nПожалуйста, свяжитесь с клиентом и согласуйте дальнейшие действия.\n\n" + text
        buttons = [[{"text": "💬 Ответить клиенту", "callback_data": "write:x:0"}]]
        if db.is_paused(client):
            buttons += RESUME_BUTTON
    sent = notify_staff(client, display, buttons=buttons or _answer_buttons(client))
    if not sent:
        return []
    try:
        msgs = json.loads(db.get_setting(f"awaitmsgs:{client}") or "[]")
    except ValueError:
        msgs = []
    for c, m in sent:
        rec = {"c": str(c), "m": m, "t": _with_name(client, text)[:4000]}
        if question_id:
            rec["qid"] = str(question_id)
            db.set_setting(f"qref:{c}:{m}", question_id)
        msgs.append(rec)
    db.set_setting(f"awaitmsgs:{client}", json.dumps(msgs[-30:], ensure_ascii=False))
    if not db.get_setting(f"await:{client}"):
        db.set_setting(f"await:{client}", str(int(time.time())))
    return sent


def _edit_msgs(msgs, note, keyboard=None):
    for x in msgs:
        kw = dict(chat_id=x["c"], message_id=x["m"], reply_markup={"inline_keyboard": keyboard or []})
        if not call("editMessageText", text=(x["t"] + "\n\n" + note)[:4096], **kw):
            call("editMessageReplyMarkup", **kw)


def copy_question_ref(chat, source, target):
    """Сохранить привязку при открытии карточки или поля ответа."""
    qid = db.get_setting(f"qref:{chat}:{source}")
    if qid:
        db.set_setting(f"qref:{chat}:{target}", qid)


def finish_question(client, qid, action, staff_name):
    """Под блокировкой клиента. Закрываем только копии вопроса, на который пришёл ответ."""
    db.set_setting(f"q_done:{qid}", action)
    msgs = json.loads(db.get_setting(f"awaitmsgs:{client}") or "[]")
    answered = [m for m in msgs if m.get("qid") == str(qid)]
    rest = [m for m in msgs if m.get("qid") != str(qid)]
    if rest:
        db.set_setting(f"awaitmsgs:{client}", json.dumps(rest, ensure_ascii=False))
    else:
        db.del_setting(f"awaitmsgs:{client}")
        db.del_setting(f"await:{client}")
    try:
        _edit_msgs(answered, f"✅ Ответил(а) клиенту — {staff_name or 'сотрудник'}",
                   RESUME_BUTTON if db.is_paused(client) else None)
    except Exception as exc:
        log.warning("Не удалось обновить отметку ответа: %s", type(exc).__name__)


def staff_answered(client, who=None):
    """Сотрудник реально написал клиенту — снимаем «ждёт ответа». Ответ через бота — сразу «✅ Ответил(а) — Имя».
    Ответ из чата магазина (аккаунт общий, кто писал — не видно) — просим нажать «✅ Ответил(а)», и тогда
    у всех будет видно имя того, кто ответил."""
    db._exec("DELETE FROM settings WHERE key LIKE 'oawait:%' AND value=?", (client,))   # заявки этого клиента — отвечены
    db.del_setting(f"delivq:{client}")             # про цену доставки флорист уже ответил(а) — в заявку пометку не ставим
    if not db.get_setting(f"await:{client}"):
        return
    try:
        msgs = json.loads(db.get_setting(f"awaitmsgs:{client}") or "[]")
    except ValueError:
        msgs = []
    db.del_setting(f"await:{client}")
    db.del_setting(f"awaitmsgs:{client}")
    if who:
        _edit_msgs(msgs, f"✅ Ответил(а) клиенту — {who}, {time.strftime('%H:%M', time.gmtime(time.time() + 3 * 3600))}",
                   RESUME_BUTTON if db.is_paused(client) else None)
        return
    db.set_setting(f"claim:{client}", json.dumps(msgs, ensure_ascii=False))
    _edit_msgs(msgs, "💬 Клиенту ответили в чате магазина — кто ответил(а), нажмите «✅ Ответил(а)»:",
               ANSWER_BUTTON + (RESUME_BUTTON if db.is_paused(client) else []))


def waiting_clients():
    """[(client, с какого времени ждёт)] — клиенты, которым ещё никто не ответил."""
    rows = db._exec("SELECT key, value FROM settings WHERE key LIKE 'await:%'").fetchall()
    return [(r["key"][6:], int(r["value"])) for r in rows if str(r["value"]).isdigit()]


RING_BTN, STOP_BTN = "🔔 Позвонить всем", "🔕 Выключить звонок"
NOANSWER_BTN, TODAY_BTN, HUMAN_BTN = "📭 Без ответа", "📋 Заказы на сегодня", "🙋 Ждут сотрудника"


def staff_kb():
    """Кнопки внизу чата у сотрудников — с цифрами: сколько без ответа / заказов на сегодня / ждут сотрудника."""
    try:
        n = _hooks["counts"]() if _hooks.get("counts") else {}
    except Exception:
        n = {}
    lab = lambda b, k: f"{b} ({n[k]})" if k in n else b
    today = (f"📋 Заказы: сегодня {n['today']} · завтра {n.get('tomorrow', 0)}" if "today" in n else TODAY_BTN)
    return {"keyboard": [[{"text": lab(NOANSWER_BTN, "noanswer")}, {"text": today}],
                         [{"text": lab(HUMAN_BTN, "human")}, {"text": RING_BTN}]],
            "resize_keyboard": True, "is_persistent": True}


def _btn(text, base):
    """Нажата ли кнопка (с цифрой в скобках или без)."""
    if base == TODAY_BTN and text.startswith("📋 Заказы"):
        return True
    return text == base or text.startswith(base + " (")
_ring_stopped_at = [0.0]          # когда кто-то нажал «Выключить звонок» — все звонки, начатые раньше, замолкают


def stop_rings():
    _ring_stopped_at[0] = time.time()


def ensure_staff_keyboard(chat):
    """Один раз присылаем сотруднику кнопки звонка внизу чата."""
    if not db.get_setting(f"kb_sent6:{chat}"):
        if send(chat, "Кнопки внизу ⬇️ цифра в скобках — сколько: «📭 Без ответа» — клиентам ещё не написали; "
                      "«📋 Заказы на сегодня»; «🙋 Ждут сотрудника» — клиенты просят живого человека; "
                      "«🔔 Позвонить всем» — позвать всех.",
                reply_markup=staff_kb()):
            db.set_setting(f"kb_sent6:{chat}", "1")


def _ring_loop(text, client=None, seconds=None, still_waiting=lambda: True):
    """Звенит у всех сотрудников: сообщение за сообщением (каждое — мелодия ≤5 с), чтобы звук шёл без перерыва.
    Останавливается: время вышло / still_waiting() == False / нажали «Выключить звонок»."""
    started = time.time()
    end = started + (seconds if seconds is not None else config.RING_MAX_MIN * 60)
    rang = False
    while time.time() < end and still_waiting() and _ring_stopped_at[0] < started:
        # Звонковые сообщения — БЕЗ клавиатуры: если удалить сообщение, к которому привязаны кнопки внизу,
        # Telegram убирает и сами кнопки (так они и «пропадали»).
        sent = [(chat, send(chat, text)) for chat in staff_chats(client)]
        rang = True
        time.sleep(5)                                        # дать мелодии доиграть
        for chat, msg in sent:
            if msg:
                call("deleteMessage", chat_id=chat, message_id=msg["message_id"])
    if rang:
        # Одно короткое сообщение остаётся: возвращает кнопки внизу и обновляет на них цифры. Без звука.
        kb = staff_kb()
        for chat in staff_chats(client):
            send(chat, text.replace("!", "").strip() + " ⬆️", reply_markup=kb, disable_notification=True)


def ring(order_id, still_waiting, client=None, quiet=False, text=None):
    """«Звонок» о новой заявке: ~RING_SECONDS секунд (по умолчанию 10), потом тишина. В тихие часы — без звонка."""
    if quiet_now():
        return                                  # тихие часы — никакого звонка
    def run():
        try:
            for chat in staff_chats(client):
                ensure_staff_keyboard(chat)
            tag = city_tag(client).replace("📍 ", "") if client else ""
            msg = text or f"🔔 Новая заявка №{db.order_no(order_id)}{' — ' + tag if tag else ''}!"
            _ring_loop(msg, client, seconds=config.RING_SECONDS, still_waiting=still_waiting)
        except Exception as e:                               # звонок не должен ронять бота
            log.warning("Звонок о заявке №%s не удался: %s", order_id, e)
    threading.Thread(target=run, daemon=True).start()


def ring_all(who):
    """Кнопка «🔔 Позвонить всем» (например, хозяйка видит, что никто не отвечает): звонок у всех ~15 секунд."""
    def run():
        try:
            _ring_loop(f"🔔 {who} зовёт: загляните в заявки!", seconds=15)
        except Exception as e:
            log.warning("Звонок всем не удался: %s", e)
    threading.Thread(target=run, daemon=True).start()


_dispatch = ThreadPoolExecutor(max_workers=4, thread_name_prefix="orders")
_inflight = set()
_dispatch_lock = threading.Lock()


def _deliver_card(chat, client, items, text, buttons):
    try:
        msg = send(chat, text, **_keyboard(buttons or SEEN_BUTTON))
        if not msg:
            return None
        db.link_staff_message(chat, msg["message_id"], client)
    except Exception as exc:
        log.warning("Карточка не подтверждена: %s", type(exc).__name__)
        return None
    if items:
        _photos.submit(_order_photos, chat, items)
    return [chat, {"message_id": msg["message_id"]}, text[:4000], False]


_photos = ThreadPoolExecutor(max_workers=3, thread_name_prefix="order-images")


def _order_photos(chat, items):
    for it in items:
        try:
            send_photo(chat, it, caption=f"{STAFF_PHOTO_MARK} {it['title']} — {it['price']} ₽", link=False,
                       **({"disable_notification": True} if quiet_now() else {}))
        except Exception:
            log.warning("Не удалось отправить фото к карточке")


def notify_staff_order(client, items, text, buttons=None, order_id=None):
    if order_id is None:
        copies = [_deliver_card(chat, client, items, text, buttons) for chat in staff_chats(client)]
        _remember_copies([copy for copy in copies if copy])
        return any(copies)
    key = f"outbox:{order_id}"
    job = dict(client=client, city=db.get_city(client) or "", items=items, text=text, buttons=buttons, pending=list(staff_chats(client)),
               sent=[], attempt=0, due=0, created=time.time())
    db.set_setting(key, json.dumps(job, ensure_ascii=False))
    _schedule(key)


def _schedule(key):
    with _dispatch_lock:
        if key in _inflight:
            return
        _inflight.add(key)
    _dispatch.submit(_dispatch_order, key)


def _dispatch_order(key):
    try:
        job = json.loads(db.get_setting(key) or "null")
        if not job or job["due"] > time.time():
            return
        oid = key.split(":", 1)[1]
        if db.get_setting(f"ostatus:{oid}") != "check" or time.time()-job["created"] > 86400:
            db.del_setting(key)
            return
        chats = list(dict.fromkeys(staff_chats(job["client"], fixed_city=job["city"])))
        targets = [chat for chat in chats if chat in job["pending"] or (not job["pending"] and not job["sent"])]
        job["pending"] = targets[:]
        job["attempt"] += 1
        job["due"] = time.time() + min(900, 30 * 2 ** min(job["attempt"]-1, 5))
        db.set_setting(key, json.dumps(job, ensure_ascii=False))
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = {pool.submit(_deliver_card, chat, job["client"], job["items"],
                                   job["text"], job["buttons"]): chat for chat in targets}
            for future in as_completed(futures):
                copy = future.result()
                if copy:
                    job["sent"].append(copy)
                    job["pending"].remove(futures[future])
                    db.set_setting(key, json.dumps(job, ensure_ascii=False))
                    db.set_setting(f"orderref:{oid}:{copy[0]}",str(copy[1]["message_id"]))
        _remember_copies(job["sent"])
        if job["sent"] and not job["pending"]:
            db.del_setting(key)
        else:
            log.warning("Заявка %s: ожидается подтверждение Telegram, попытка %s", oid, job["attempt"])
    except Exception:
        log.exception("Ошибка очереди заявок")
    finally:
        with _dispatch_lock:
            _inflight.discard(key)


def retry_orders():
    while True:
        try:
            for key, raw in db.settings_like("outbox:%"):
                if json.loads(raw)["due"] <= time.time():
                    _schedule(key)
        except Exception:
            log.exception("Не удалось проверить очередь заявок")
        time.sleep(10)


def photo_bytes(photo):
    """Байты фото клиента: Telegram file_id или ссылка (Инстаграм). Ошибка — None."""
    try:
        if str(photo).startswith("http"):
            return requests.get(photo, timeout=30).content
        f = call("getFile", file_id=photo)
        return requests.get(f"https://api.telegram.org/file/bot{config.TELEGRAM_TOKEN}/{f['file_path']}", timeout=30).content
    except Exception as e:
        log.warning("Не удалось скачать фото: %s", e)
        return None


def _recognize_voice(voice):
    """Скачивает голосовое и превращает в текст. Возвращает (текст, сообщение_об_ошибке) — одно пустое."""
    if voice.get("duration", 0) > speech.MAX_SECONDS:
        return "", (f"Голосовое длиннее {speech.MAX_SECONDS} секунд — пока понимаю только короткие. "
                    "Запишите покороче или напишите текстом 🙏")
    try:
        file = call("getFile", file_id=voice["file_id"])
        url = f"https://api.telegram.org/file/bot{config.TELEGRAM_TOKEN}/{file['file_path']}"
        audio = requests.get(url, timeout=30).content
        text = speech.recognize_ogg(audio)
    except Exception as e:
        log.warning("Не удалось распознать голосовое: %s", e)
        llm.note_diag("Голосовые", False, e)
        return "", "Не получилось разобрать голосовое 😔 Напишите, пожалуйста, текстом."
    llm.note_diag("Голосовые", True)
    if not text:
        return "", "Не расслышала 🙈 Напишите, пожалуйста, текстом."
    return text, ""


def _quoted_ref(msg, chat_id=None):
    """Если клиент ответил (reply) на фото/сообщение — возвращает ссылку на букет (его подпись), чтобы бот понял,
    о каком именно букете речь. Сначала НАДЁЖНО: по id нашего фото находим точный букет (не зависим от того,
    отдал ли Telegram подпись). Иначе — берём подпись/текст из ответа. Передаётся в respond отдельно (quote)."""
    r = msg.get("reply_to_message")
    if not r:
        return ""
    if chat_id is not None:
        code = db.photo_code(chat_id, r.get("message_id"))
        if code:
            it = catalog.get(code)
            if it:
                return f"{it['title']} — {it['price']} ₽"
    ref = (r.get("caption") or r.get("text") or "").strip()
    return "" if ref.startswith(STAFF_PHOTO_MARK) else ref


# ---------- Обработка сообщений от сотрудников ----------

def _handle(msg, deliver):
    chat_id = msg["chat"]["id"]
    user_id = msg.get("from", {}).get("id")
    text = (msg.get("text") or "").strip()

    secret = config.secret_reply_for(text)              # секретный код — отвечаем и больше ничего не делаем
    if secret:
        send(chat_id, secret)
        return
    if text.startswith("/agent") and config.QA_REPORT_TO and user_id == config.QA_REPORT_TO and _hooks.get("agent_link"):
        link = _hooks["agent_link"]()
        intro = ("🤖 Мой ИИ-агент работает в офисе: сам переписывается с ботом как разные клиенты, находит ошибки "
                 "и чинит их. Откройте — посмотрите и спросите его, как идут дела 👇")
        ok = send(chat_id, intro, reply_markup={"inline_keyboard": [[{"text": "🏢 Открыть офис агента", "web_app": {"url": link}}]]})
        if not ok:                          # Telegram не принял кнопку-приложение — даём обычную ссылку
            send(chat_id, intro + "\n" + link,
                 reply_markup={"inline_keyboard": [[{"text": "🏢 Открыть офис агента", "url": link}]]})
        call("setChatMenuButton", chat_id=chat_id,
             menu_button={"type": "web_app", "text": "🤖 Агент", "web_app": {"url": link}})
        return
    # 🛡 «Щит» — расходы на ИИ и защита (только владельцу бота, Абдулла 18.11).
    if re.fullmatch(r"\s*(?:/shield|/shit|/щит|щит|🛡\ufe0f?)\s*", text or "", re.I) and config.QA_REPORT_TO \
            and user_id == config.QA_REPORT_TO and _hooks.get("on_shield"):
        send(chat_id, _hooks["on_shield"](), reply_markup={"inline_keyboard": [[{"text": "🔄 Обновить", "callback_data": "shield:x:0"}]]})
        return
    if text.startswith("/qa") and config.QA_REPORT_TO and user_id == config.QA_REPORT_TO and _hooks.get("on_qa"):
        answer, link = _hooks["on_qa"](text[3:].strip())      # «тайный покупатель» — только владельцу бота
        send(chat_id, answer, **({"reply_markup": {"inline_keyboard": [[{"text": "🕵️ Открыть проверку: ▶️ Старт / ⏹ Стоп",
                                                                       "url": link}]]}} if link else {}))
        return
    if not config.is_staff(user_id):
        if text.startswith("/start") or text.startswith("/myid"):
            send(chat_id, f"Ваш ID: {user_id}\nДоступ к боту закрыт. Передайте этот номер администратору.")
        return
    replied = (msg.get("reply_to_message") or {}).get("message_id")
    qid = db.get_setting(f"bqreply:{chat_id}:{replied}") if replied else None
    if qid:
        if _hooks.get("on_bouquet"):
            result = _hooks["on_bouquet"](qid, chat_id, user_id, replied, text=text)
            if result not in ("Предложение отправлено.", "Ответьте на запрос суммы."):
                send(chat_id, result)
        return
    ensure_staff_keyboard(chat_id)          # кнопки «🔔 Позвонить всем / 🔕 Выключить звонок» внизу — один раз
    if text in ("/zvonok", "/ring", "/звонок"):
        text = RING_BTN

    if msg.get("voice") and not text:
        text, err = _recognize_voice(msg["voice"])
        if err:
            send(chat_id, err)
            return
        if not text:
            return
        send(chat_id, f"🎤 Распознал: «{text}»")

    # Клиент прислал фото букета (режим проверки) — бот не видит картинок, отдаём флористу.
    if (msg.get("photo") and db.is_test_mode(chat_id)
            and not msg.get("reply_to_message") and not text.startswith("/")):
        _client_photo(f"tg:{chat_id}", msg)
        return

    # Стикер / фото / гифка и т.п. без текста — в режиме проверки не роняем разговор, а передаём боту пометку
    if not text and db.is_test_mode(chat_id) and any(msg.get(k) for k in
            ("sticker", "photo", "animation", "video", "document", "video_note")):
        kind = next(k for k in ("sticker", "photo", "animation", "video", "document", "video_note") if msg.get(k))
        names = {"sticker": "стикер", "photo": "фото", "animation": "гифку", "video": "видео",
                 "document": "файл", "video_note": "видео-кружок"}
        text = f"[Клиент прислал {names.get(kind, kind)}, без текста]"

    if _hooks.get("on_cards"):
        for label, action in ((HUMAN_BTN,"waiting"),(NOANSWER_BTN,"unanswered"),(TODAY_BTN,"orders")):
            if _btn(text,label):
                return _hooks["on_cards"](chat_id,user_id,action)
    if _btn(text, HUMAN_BTN) and _hooks.get("on_report"):
        send(chat_id, _hooks["on_report"]("human")[0], reply_markup=staff_kb())
        return
    if text == RING_BTN:
        ring_all(_staff_name(msg.get("from")))
        send(chat_id, "🔔 Звоню всем ~15 секунд.", reply_markup=staff_kb())
        return
    if text == "/cards" and _hooks.get("on_cards"):
        return _hooks["on_cards"](chat_id, user_id)
    if (_btn(text, NOANSWER_BTN) or _btn(text, TODAY_BTN)) and _hooks.get("on_report"):
        rep, ids = _hooks["on_report"]("noanswer" if _btn(text, NOANSWER_BTN) else "today")
        # Под списком — кнопки «№17», «№19»…: нажал — бот присылает эту заявку целиком (с кнопками).
        rows = [[{"text": f"№{db.order_no(i)}", "callback_data": f"show:x:{i}"} for i in ids[k:k + 4]] for k in range(0, len(ids[:24]), 4)]
        if _btn(text, TODAY_BTN) and _hooks.get("on_cards"):
            rows.insert(0, [{"text": "🗂 Компактно · по два заказа", "callback_data": "cards:open:0"}])
        kb = staff_kb()
        if rows and db.get_setting(f"kbshown:{chat_id}") != json.dumps(kb, ensure_ascii=False):
            # Цифры на кнопках внизу устарели — обновить их можно только новым сообщением с кнопками:
            # список — с обновлёнными кнопками внизу, а номера «№…» — отдельным сообщением под ним.
            send(chat_id, rep, reply_markup=kb)
            send(chat_id, "Открыть заявку — нажмите номер 👇", reply_markup={"inline_keyboard": rows})
            db.set_setting(f"kbshown:{chat_id}", json.dumps(kb, ensure_ascii=False))
        elif rows:
            send(chat_id, rep, reply_markup={"inline_keyboard": rows})
        else:
            send(chat_id, rep, reply_markup=kb)
            db.set_setting(f"kbshown:{chat_id}", json.dumps(kb, ensure_ascii=False))
        return
    if text == STOP_BTN:
        stop_rings()
        send(chat_id, "🔕 Звонок выключен.", reply_markup=staff_kb())
        return
    if text.startswith("/start") or text.startswith("/help"):
        send(chat_id, "Здравствуйте! Сюда будут приходить заказы и вопросы из Инстаграма.\n\n"
                      "• Ответить клиенту: нажмите «Ответить» на сообщении бота и напишите текст.\n"
                      "• /pause — ответом на сообщение: бот замолчит с этим клиентом.\n"
                      "• /resume — ответом на сообщение: бот снова отвечает.\n"
                      "• /test — проверить бота: пишите сюда как клиент. /reset — начать проверку заново.\n"
                      "• /resume или /reset без ответа на сообщение — снять паузу/начать заново ВАШ разговор "
                      "(и здесь, и в Telegram магазина).\n"
                      "• /biz — кому бот отвечает в Telegram магазина.\n"
                      "• /city — заявки какого города получать на этом телефоне.\n"
                      "• 🔔 Позвонить всем — кнопка внизу.\n"
                      f"• /myid — ваш ID ({user_id}).", reply_markup=staff_kb())
        return
    if text.startswith("/myid"):
        send(chat_id, f"Ваш ID: {user_id}, ID этого чата: {chat_id}")
        return
    if text.startswith("/biz"):
        _biz_command(chat_id, text)
        return
    if text.startswith("/city"):
        _city_command(chat_id, user_id, text)
        return
    if text.startswith("/test"):
        if db.is_test_mode(chat_id):
            db.set_test_mode(chat_id, False)
            send(chat_id, "Режим проверки выключен.")
        else:
            db.set_test_mode(chat_id, True)
            db.resume(f"tg:{chat_id}")
            send(chat_id, "🧪 Режим проверки включён. Пишите как клиент, например: «Здравствуйте, сколько стоят розы?»\n"
                          "/reset — начать разговор заново. Выключить — снова /test")
        return
    if not msg.get("reply_to_message") and text.startswith(("/resume", "/reset")):
        # Команды для СВОЕГО разговора с ботом (без ответа на сообщение): и в режиме /test,
        # и в Telegram магазина (сотрудник проверяет бота как клиент) — снимаем паузу, «обиду» и счётчики.
        for own in (f"tg:{chat_id}", f"tgb:{user_id}"):
            db.resume(own)
            for k in ("rude", "offtopic"):
                db.del_setting(f"{k}:{own}")
            if text.startswith("/reset"):
                db.clear_history(own)
        if not db.is_test_mode(chat_id):
            send(chat_id, "🔄 Ваш разговор с ботом в Telegram магазина начат заново."
                 if text.startswith("/reset") else "▶️ Бот снова отвечает вам в Telegram магазина.")
            return
        if text.startswith("/reset"):
            send(chat_id, "🔄 Начали заново: бот забыл тестовый разговор. Пишите как новый клиент.",
                 reply_markup=staff_kb())
        else:
            send(chat_id, "▶️ Бот снова отвечает в режиме проверки.")
        return

    reply_to = msg.get("reply_to_message")
    if reply_to:
        # Ответ суммой на «Сумма к оплате заказа №… — ответьте итоговой суммой» → QR на эту сумму клиенту.
        pay_oid = db.get_setting(f"payprompt:{chat_id}:{reply_to['message_id']}")
        m_sum = re.fullmatch(r"\s*(\d[\d\s]{0,7})(?:[.,]\d{1,2})?\s*(?:₽|р\.?|руб\w*)?\s*", text or "")
        if pay_oid and m_sum and _hooks.get("on_pay"):
            send(chat_id, "💳 " + _hooks["on_pay"](int(pay_oid), re.sub(r"\s", "", m_sum.group(1))))
            return
        client = db.client_for_staff_message(chat_id, reply_to["message_id"])
        if client:
            if text.startswith("/pause"):
                db.pause(client, 24 * 365)
                send(chat_id, "⏸ Бот молчит с этим клиентом. Включить — /resume ответом на сообщение.")
            elif text.startswith("/resume"):
                if db.get_setting("photo_manual:" + client) and _hooks.get("on_resume"):
                    send(chat_id, _hooks["on_resume"](client))
                else:
                    db.resume(client)
                    send(chat_id, "▶️ Бот снова отвечает этому клиенту.")
            elif text:
                qid = db.get_setting(f"qref:{chat_id}:{reply_to['message_id']}")
                try:
                    sent = deliver(client, text, from_staff=True, question_id=qid, staff_name=_staff_name(msg.get("from")))
                except Exception as exc:
                    log.warning("Нет подтверждения ответа клиенту: %s", type(exc).__name__)
                    sent = False
                if not sent:
                    send(chat_id, "Не удалось подтвердить отправку. Проверьте актуальность вопроса и чат перед повтором.")
                    return
                if not qid:
                    staff_answered(client, _staff_name(msg.get("from")))
                send(chat_id, "✅ Передал клиенту.")
            return

    if db.is_test_mode(chat_id) and text:
        remember_name(f"tg:{chat_id}", msg.get("from"))
        deliver(f"tg:{chat_id}", text, from_staff=False, quote=_quoted_ref(msg, chat_id))
        return

    send(chat_id, "Чтобы ответить клиенту, нажмите «Ответить» на сообщении бота. Проверить бота — /test")


# ---------- Клиенты из бизнес-аккаунта @na_romashkee (Telegram Business) ----------

def _handle_business_connection(update):
    """Магазин подключил/обновил бота в настройках Telegram Business — запоминаем id подключения."""
    bc = update.get("business_connection", {})
    conn = bc.get("id")
    if conn:
        db.set_setting("biz_conn_id", conn)
        log.info("Telegram Business: подключение %s (включено=%s)", conn, bc.get("is_enabled"))


def biz_open():
    """True — бот отвечает всем клиентам бизнес-аккаунта; по умолчанию — только разрешённым."""
    return db.get_setting("biz_mode") == "all"


def biz_allowed_ids():
    ids = {int(x) for x in (db.get_setting("biz_allow") or "").split(",") if x.strip().lstrip("-").isdigit()}
    return ids | set(config.TELEGRAM_STAFF_IDS)


def biz_allowed(user_id):
    return biz_open() or user_id in biz_allowed_ids() or config.is_staff(user_id)


def _biz_remember(user):
    """Запоминаем последних писавших (чтобы сотрудник мог добавить нужного по /biz)."""
    uid = user.get("id")
    name = " ".join(x for x in (user.get("first_name"), user.get("last_name")) if x) or "без имени"
    if user.get("username"):
        name += f" @{user['username']}"
    seen = [x for x in (db.get_setting("biz_seen") or "").split("\n") if x and not x.startswith(f"{uid}|")]
    seen.insert(0, f"{uid}|{name}")
    db.set_setting("biz_seen", "\n".join(seen[:10]))


def _biz_command(chat_id, text):
    """/biz — кому бот отвечает в бизнес-аккаунте; /biz_add ID, /biz_del ID, /biz_all, /biz_only."""
    cmd, _, arg = text.partition(" ")
    arg = arg.strip()
    allow = [x for x in (db.get_setting("biz_allow") or "").split(",") if x.strip()]
    if cmd == "/biz_add" and arg.lstrip("-").isdigit():
        if arg not in allow:
            allow.append(arg)
        db.set_setting("biz_allow", ",".join(allow))
        send(chat_id, f"✅ Добавил {arg}: бот будет ему отвечать.")
        return
    if cmd == "/biz_del" and arg.lstrip("-").isdigit():
        db.set_setting("biz_allow", ",".join(x for x in allow if x != arg))
        send(chat_id, f"🗑 Убрал {arg}.")
        return
    if cmd == "/biz_all":
        db.set_setting("biz_mode", "all")
        send(chat_id, "🌸 Бот теперь отвечает ВСЕМ клиентам. Вернуть «только свои» — /biz_only")
        return
    if cmd == "/biz_only":
        db.set_setting("biz_mode", "only")
        send(chat_id, "🔒 Бот отвечает только разрешённым. Список — /biz")
        return
    seen = [x.split("|", 1) for x in (db.get_setting("biz_seen") or "").split("\n") if "|" in x]
    lines = ["🌸 Бот отвечает ВСЕМ клиентам." if biz_open() else
             "🔒 Бот отвечает только разрешённым (остальным молчит):",
             "Разрешены: " + (", ".join(str(x) for x in sorted(biz_allowed_ids())) or "никто")]
    if seen:
        lines.append("\nНедавно писали магазину (бот им молчал):")
        lines += [f"• {name} — /biz_add {uid}" for uid, name in seen]
    lines.append("\n/biz_add ID — добавить, /biz_del ID — убрать, /biz_all — отвечать всем, /biz_only — только своим")
    send(chat_id, "\n".join(lines))


def _voice_delivery_review(text):
    """Показываем только явно названные улицу, дом и время, без остальной расшифровки."""
    from . import brain
    t = " ".join(brain._spoken_money_time(text).split())
    if re.search(r"открытк|самовывоз|не достав|не привоз", t, re.I):
        return ""
    address = re.findall(
        r"\b(?:ул\.?|улиц[аеуы]|проспект|переулок|адрес[:]?|шоссе)\s+"
        r"[а-яё-]+(?:\s+[а-яё-]+){0,2}?,?\s+(?:(?:дом|д\.)\s*)?\d{1,4}[а-яё]?(?:/\d+)?"
        r"(?![\w:/])(?:,?\s+(?:кв\.?|квартира)\s*\d{1,4}\b)?", t, re.I)
    if len(address) != 1 or re.search(r"\s[скв]\s+\d+$", address[0], re.I):
        return ""
    rest = t.replace(address[0], " ")
    when = brain._latest_time([rest]) if re.search(r"\d:\d\d|\b[скв]\s+\d", rest, re.I) else ""
    if when:
        return f"🎤 Проверьте, пожалуйста, адрес и время — {address[0]} · {when}"
    return f"🎤 Проверьте, пожалуйста, адрес — {address[0]}. Если что-то не так, напишите текстом."


def _handle_business(update, deliver):
    """Сообщение в личных чатах бизнес-аккаунта магазина. Клиент -> бот отвечает; сотрудник сам -> бот молчит."""
    msg = update.get("business_message")
    if not msg:
        return  # отредактированные/удалённые сообщения не обрабатываем
    conn = msg.get("business_connection_id")
    if conn:
        db.set_setting("biz_conn_id", conn)
    chat_id = msg.get("chat", {}).get("id")
    from_id = msg.get("from", {}).get("id")
    if chat_id is None:
        return
    client = f"tgb:{chat_id}"
    if from_id == chat_id:
        remember_name(client, msg.get("from"))

    # Режим «только свои»: пока бот не готов, отвечает лишь разрешённым (Абдулла, хозяйка);
    # остальным клиентам молчит — им отвечают флористы сами.
    if from_id == chat_id and config.biz_ignored(msg.get("from")):
        return                       # этому человеку бот не отвечает никогда (shop.json → biz_ignore)
    if from_id == chat_id and not biz_allowed(chat_id):
        _biz_remember(msg.get("from", {}))
        return

    # В личном чате id чата == id собеседника-клиента. Если отправитель НЕ клиент — это владелец аккаунта:
    # либо наш собственный ответ (вернулся обновлением), либо живой сотрудник ответил сам.
    if from_id != chat_id:
        if db.was_sent_by_bot(f"biz:{chat_id}:{msg.get('message_id')}"):
            return  # это наш же ответ, не реагируем
        db.pause(client, config.HUMAN_PAUSE_HOURS)  # сотрудник вступил в разговор — бот умолкает
        staff_answered(client)
        said = (msg.get("text") or msg.get("caption") or "").strip()
        if said:   # слова флориста — в историю: после «🤖 Вернуть бота» бот продолжит с учётом того, о чём договорились
            db.add_message(client, "assistant", f"(флорист) {said}")
        return

    text = (msg.get("text") or msg.get("caption") or "").strip()
    if msg.get("voice") and not text:
        text, err = _recognize_voice(msg["voice"])
        if err:
            if not db.is_paused(client):       # бот на паузе (отвечает флорист) — не вмешиваемся
                send_client(client, err)
            return
        if not text:
            return
        if not db.is_paused(client) and not db.get_setting(f"cardstep:{client}"):
            try:
                review = _voice_delivery_review(text)
                if review:
                    send_client(client, review)
            except Exception as exc:
                log.warning("Не удалось показать адрес из голосового: %s", type(exc).__name__)
    if msg.get("photo"):
        _client_photo(client, msg)
        return
    if text:
        deliver(client, text, quote=_quoted_ref(msg, chat_id))


def _handle_callback(cq, on_check):
    """Сотрудник нажал кнопку: под заявкой (chk:<действие>:<номер заказа>), под фото клиента (ph:…:<номер>)
    или под вопросом бота (q:yes|no|other:<номер вопроса>)."""
    user_id = cq.get("from", {}).get("id")
    if (cq.get("data") or "").startswith("shield:"):        # «🔄 Обновить» под 🛡 Щитом — только владельцу
        m0 = cq.get("message") or {}
        if not (config.QA_REPORT_TO and user_id == config.QA_REPORT_TO and _hooks.get("on_shield")):
            call("answerCallbackQuery", callback_query_id=cq["id"], text="Нет доступа")
            return
        call("answerCallbackQuery", callback_query_id=cq["id"], text="Обновлено")
        call("editMessageText", chat_id=m0.get("chat", {}).get("id"), message_id=m0.get("message_id"),
             text=_hooks["on_shield"](), reply_markup={"inline_keyboard": [[{"text": "🔄 Обновить", "callback_data": "shield:x:0"}]]})
        return
    if not config.is_staff(user_id):
        call("answerCallbackQuery", callback_query_id=cq["id"], text="Нет доступа")
        return
    parts = (cq.get("data") or "").split(":")
    m = cq.get("message") or {}
    who = cq.get("from", {}).get("first_name") or "сотрудник"
    if parts[0] == "bq":
        result = "Карточка недоступна."
        if len(parts) == 4 and _hooks.get("on_bouquet"):
            result = _hooks["on_bouquet"](parts[2], m.get("chat", {}).get("id"), user_id,
                                          m.get("message_id"), action=parts[1], revision=parts[3])
        return call("answerCallbackQuery", callback_query_id=cq["id"], text=result[:200])
    if parts[0] == "cards":
        call("answerCallbackQuery", callback_query_id=cq["id"])
        chat = m.get("chat", {}).get("id")
        if (chat and _hooks.get("on_cards") and len(parts) == 3 and re.fullmatch(r"[0-9]{1,19}", parts[2])
                and parts[1] in ("open", "page", "detail", "reply", "photo", "waiting", "unanswered",
                                 "orders", "unread", "request", "picture")):
            if parts[1] == "open":
                return _hooks["on_cards"](chat, user_id)
            return _hooks["on_cards"](chat, user_id, parts[1], int(parts[2]), m.get("message_id"))
        return
    if parts[0] == "fare" and _hooks.get("on_fare"):
        return _hooks["on_fare"](cq)
    if parts[0] == "write":
        # «💬 Написать клиенту»: бот открывает поле ответа — следующее сообщение флориста уйдёт этому клиенту
        # (от имени магазина), а у всех появится «✅ Ответил(а) клиенту — Имя».
        client = db.client_for_staff_message(m.get("chat", {}).get("id"), m.get("message_id")) if m else None
        call("answerCallbackQuery", callback_query_id=cq["id"])
        if not client:
            return
        name = client_name(client) or "клиенту"
        msg = send(m["chat"]["id"], f"✍️ Напишите ответ {name} — просто отправьте сообщение сюда, оно уйдёт клиенту 🌸",
                   reply_markup={"force_reply": True, "input_field_placeholder": "Сообщение клиенту…"})
        if msg:
            db.link_staff_message(m["chat"]["id"], msg["message_id"], client)
            copy_question_ref(m["chat"]["id"], m["message_id"], msg["message_id"])
        return
    if parts[0] == "ans":
        client = db.client_for_staff_message(m.get("chat", {}).get("id"), m.get("message_id")) if m else None
        if client and db.get_setting(f"await:{client}"):
            call("answerCallbackQuery", callback_query_id=cq["id"], show_alert=True,
                 text="Не вижу вашего ответа клиенту 🙏 Сначала напишите ему (в чате магазина или ответом на это "
                      "сообщение) — отметка поставится сама.")
        elif client and db.get_setting(f"claim:{client}"):
            # Ответили из чата магазина — нажавший «Ответил(а)» и есть тот, кто ответил: показываем всем.
            try:
                msgs = json.loads(db.get_setting(f"claim:{client}") or "[]")
            except ValueError:
                msgs = []
            db.del_setting(f"claim:{client}")
            _edit_msgs(msgs, f"✅ Ответил(а) клиенту — {_staff_name(cq.get('from'))}, "
                             f"{time.strftime('%H:%M', time.gmtime(time.time() + 3 * 3600))}",
                       RESUME_BUTTON if db.is_paused(client) else None)
            call("answerCallbackQuery", callback_query_id=cq["id"], text="Отмечено ✅")
            if _rest_buttons(m):
                _mark_done(m, "", _rest_buttons(m))
        else:
            call("answerCallbackQuery", callback_query_id=cq["id"], text="Уже отмечено ✅")
            _mark_done(m, "", _rest_buttons(m))
        return
    if parts[0] == "bot":
        # «🤖 Вернуть бота»: флорист закончил(а) — бот снова ведёт клиента.
        client = db.client_for_staff_message(m.get("chat", {}).get("id"), m.get("message_id")) if m else None
        if not client:
            call("answerCallbackQuery", callback_query_id=cq["id"], text="Не нашла клиента для этого сообщения.")
            return
        res = _hooks["on_resume"](client) if _hooks.get("on_resume") else "Бот снова ведёт клиента 🤖"
        call("answerCallbackQuery", callback_query_id=cq["id"], text=res[:200])
        rest = [r for r in ((m.get("reply_markup") or {}).get("inline_keyboard") or [])
                if not any(str(b.get("callback_data") or "").startswith(("bot:", "ans:")) for b in r)]
        _mark_done(m, f"🤖 Бот снова ведёт клиента — вернул(а) {_staff_name(cq.get('from'))}, "
                      f"{time.strftime('%H:%M', time.gmtime(time.time() + 3 * 3600))}", rest or None)
        return
    if parts[0] == "show" and parts[2].isdigit() and _hooks.get("on_show"):
        call("answerCallbackQuery", callback_query_id=cq["id"])
        _hooks["on_show"](m.get("chat", {}).get("id"), int(parts[2]))
        return
    if parts[0] == "stopring":
        stop_rings()
        call("answerCallbackQuery", callback_query_id=cq["id"], text="Звонок выключен 🔕")
        return
    if parts[0] == "seen":
        # Всплывающее окно: КТО этот клиент (имя в Telegram, город, контакты) — чтобы сразу понять, о ком речь.
        client = db.client_for_staff_message(m.get("chat", {}).get("id"), m.get("message_id")) if m else None
        call("answerCallbackQuery", callback_query_id=cq["id"], show_alert=True,
             text=(client_card(client) if client else "Отмечено ✅")[:200])
        _mark_done(m, f"👁 Просмотрено — {_staff_name(cq.get('from'))}, "
                      f"{time.strftime('%H:%M', time.gmtime(time.time() + 3 * 3600))}")
        return
    if parts[0] == "more":
        # Флорист просит: «скинь клиенту ещё варианты» — бот сам отправляет новые букеты в чат этого клиента.
        client = db.client_for_staff_message(m.get("chat", {}).get("id"), m.get("message_id")) if m else None
        res = _hooks["on_more"](client) if client and _hooks.get("on_more") else "Не нашла клиента для этого сообщения."
        call("answerCallbackQuery", callback_query_id=cq["id"], text=res[:200])
        return
    handler = {"chk": on_check, "ph": _hooks.get("on_photo_button"), "q": _hooks.get("on_question"),
               "pay": _hooks.get("on_pay"), "dlv": _hooks.get("on_delivered")}.get(parts[0]) if len(parts) == 3 else None
    if not handler or not parts[2].isdigit():
        call("answerCallbackQuery", callback_query_id=cq["id"])
        return
    if parts[0] == "q":
        # Совпадение номера вопроса и той самой карточки. Отметку ставит finish_question после отправки.
        ref = db.get_setting(f"qref:{m.get('chat', {}).get('id')}:{m.get('message_id')}")
        result = (handler(int(parts[2]), parts[1], _staff_name(cq.get("from")))
                  if ref == parts[2] else "Карточка устарела. Проверьте переписку.")
        return call("answerCallbackQuery", callback_query_id=cq["id"], text=result[:200])
    if parts[0] == "chk":
        db.set_setting(f"owho:{parts[2]}", _staff_name(cq.get("from")))
    result = handler(int(parts[2]), parts[1])
    call("answerCallbackQuery", callback_query_id=cq["id"], text=result[:200])
    if m:
        # Кнопки убираем (чтобы не нажали второй раз) и дописываем в само сообщение, кто и что отметил.
        # ТЗ п.11: после проверки под заявкой остаётся кнопка «📦 Заказ доставлен» — до неё заказ «активный».
        # Абдулла: под заявкой — «💬 Открыть чат с клиентом», «✅ Ответил(а)» и «📦 Заказ доставлен».
        keep = None
        if parts[0] == "chk":
            cl = db.client_for_staff_message(m.get("chat", {}).get("id"), m.get("message_id"))
            dlv = [{"text": "📦 Заказ доставлен", "callback_data": f"dlv:x:{parts[2]}"}]
            url = _chat_url(cl) if cl else ""
            keep = ANSWER_BUTTON + [dlv + ([{"text": "💬 Открыть чат", "url": url}] if url else [])]
        _mark_done(m, f"✅ Отмечено — {_staff_name(cq.get('from'))}: {result.split(' — ')[0].split(': ', 1)[-1]}", keep)


def _rest_buttons(m):
    """Кнопки сообщения без «✅ Ответил(а)» — «Открыть чат» и «📦 Заказ доставлен» под заявкой остаются."""
    rows = ((m or {}).get("reply_markup") or {}).get("inline_keyboard") or []
    rest = [r for r in rows if not any(str(b.get("callback_data") or "").startswith("ans:") for b in r)]
    return rest if any(str(b.get("callback_data") or "").startswith("dlv:") for r in rest for b in r) else None


def _staff_name(user):
    """Кто из сотрудников нажал: имя + @ник (если есть)."""
    u = user or {}
    name = " ".join(x for x in (u.get("first_name"), u.get("last_name")) if x) or "сотрудник"
    return f"{name} @{u['username']}" if u.get("username") else name


def client_card(client):
    """Коротко о клиенте для всплывающего окна: имя в Telegram, город, имя/телефон из заказа."""
    import json as _json
    lines = [f"👤 {client_name(client) or 'Клиент ' + client.split(':', 1)[-1]}"]
    city = db.get_city(client)
    if city:
        lines.append(f"📍 {city}")
    try:
        ct = _json.loads(db.get_setting(f"contacts:{client}") or "{}")
    except ValueError:
        ct = {}
    if ct.get("me_name") or ct.get("me_phone"):
        lines.append(f"Заказчик: {ct.get('me_name', '')} {ct.get('me_phone', '')}".strip())
    if ct.get("to_name") or ct.get("to_phone"):
        lines.append(f"Получатель: {ct.get('to_name', '')} {ct.get('to_phone', '')}".strip())
    return "\n".join(lines)


def _edit(method, **kw):
    """Правка сообщения; если Telegram не принял кнопку-ссылку на клиента (tg://user — приватность клиента),
    повторяем те же кнопки без неё."""
    ok = call(method, **kw)
    kb = (kw.get("reply_markup") or {}).get("inline_keyboard") or []
    if not ok and "tg://user" in json.dumps(kb, ensure_ascii=False):
        kb2 = [[b for b in r if "tg://user" not in str(b.get("url") or "")] for r in kb]
        kw["reply_markup"] = {"inline_keyboard": [r for r in kb2 if r]}
        ok = call(method, **kw)
    return ok


def _mark_done(m, note, keyboard=None):
    """Дописывает в сообщение сотрудникам отметку («✅ Отмечено — Маша: Всё верно») и убирает кнопки."""
    if not m:
        return
    kw = dict(chat_id=m["chat"]["id"], message_id=m["message_id"], reply_markup={"inline_keyboard": keyboard or []})
    if not note:
        _edit("editMessageReplyMarkup", **kw)
        return
    if m.get("text") is not None:
        ok = _edit("editMessageText", text=(m["text"] + "\n\n" + note)[:4096], **kw)
    elif m.get("caption") is not None or m.get("photo"):
        ok = _edit("editMessageCaption", caption=((m.get("caption") or "") + "\n\n" + note)[:1024], **kw)
    else:
        ok = None
    if not ok:
        _edit("editMessageReplyMarkup", **kw)
    # Та же заявка/сообщение у ДРУГИХ сотрудников — ставим ту же отметку и убираем кнопки и у них.
    try:
        copies = json.loads(db.get_setting(f"copies:{m['chat']['id']}:{m['message_id']}") or "[]")
    except ValueError:
        copies = []
    for cp in copies:
        if str(cp["c"]) == str(m["chat"]["id"]) and cp["m"] == m["message_id"]:
            continue
        kw2 = dict(chat_id=cp["c"], message_id=cp["m"], reply_markup={"inline_keyboard": keyboard or []})
        if cp.get("p"):
            ok2 = _edit("editMessageCaption", caption=(cp["t"] + "\n\n" + note)[:1024], **kw2)
        else:
            ok2 = _edit("editMessageText", text=(cp["t"] + "\n\n" + note)[:4096], **kw2)
        if not ok2:
            _edit("editMessageReplyMarkup", **kw2)


def run_polling(deliver, on_check):
    """Получает сообщения из Telegram (в отдельном потоке)."""
    offset = None
    call("deleteWebhook")
    allowed = ["message", "callback_query", "business_connection", "business_message"]
    while True:
        try:
            updates = call("getUpdates", timeout=50, offset=offset, allowed_updates=allowed) or []
            for u in updates:
                offset = u["update_id"] + 1
                try:
                    if "message" in u:
                        _handle(u["message"], deliver)
                    elif "callback_query" in u:
                        _handle_callback(u["callback_query"], on_check)
                    elif "business_message" in u:
                        _handle_business(u, deliver)
                    elif "business_connection" in u:
                        _handle_business_connection(u)
                except Exception:
                    log.exception("Ошибка при обработке обновления Telegram")
        except Exception:
            log.exception("Ошибка Telegram, повтор через 5 сек")
            time.sleep(5)


def start(deliver, on_check, on_photo=None, on_photo_button=None, on_question=None, on_more=None, on_pay=None,
          on_report=None, on_show=None, counts=None, on_delivered=None, on_resume=None, on_qa=None, agent_link=None,
          on_shield=None, on_fare=None, on_cards=None, on_bouquet=None):
    _hooks.update(on_bouquet=on_bouquet, on_cards=on_cards, on_fare=on_fare, on_photo=on_photo, on_photo_button=on_photo_button, on_question=on_question, on_more=on_more,
                  on_pay=on_pay, on_report=on_report, on_show=on_show, counts=counts, on_delivered=on_delivered,
                  on_resume=on_resume, on_qa=on_qa, agent_link=agent_link, on_shield=on_shield)
    if not config.TELEGRAM_TOKEN:
        log.warning("TELEGRAM_TOKEN не задан — Telegram выключен")
        return
    threading.Thread(target=run_polling, args=(deliver, on_check), daemon=True).start()
