"""Client and Telegram adapters for the photo quote, serialized by app._client_locks."""
import json
import re
from time import time as _now
from . import brain, db, photo_order as po, telegram_bot as tg


def users(c):
    return [m["content"] for m in db.history(c, 100) if m["role"] == "user"]


def buttons(q):
    actions = list(po.MAIN)
    if q.get("manual") and not q.get("prompt"):
        actions = [("update", "✏️ Внести договорённости"), ("resume", "🤖 Вернуть бота в чат")]
    elif q.get("prompt"):
        actions = [("cancel", "Отменить ввод")]
        if q.get("pending"):
            actions[:0] = [("approve", "✅ Подтвердить сумму"), ("correct", "✏️ Исправить сумму")]
    elif q.get("recheck"):
        actions = [("stock_ok", "✅ Наличие, состав и цена актуальны"), po.MAIN[-1]]
    elif q["phase"] != "waiting":
        actions = [po.MAIN[-1]]
    if q.get("before") and not q.get("approved") and not q.get("prompt"):
        actions.append(("agreed", "✅ Состав согласован"))
    rows = [[{"text": title, "callback_data": f"bq:{action}:{q['id']}:{q['revision']}"}]
            for action, title in actions]
    if q.get("manual") and (url := tg._chat_url(q["client"])):
        rows.insert(0, [{"text": "💬 Открыть чат с клиентом", "url": url}])
    return rows


def caption(q):
    c = q["client"]
    d = brain._known_order(c)
    msgs = users(c)
    unknown = "Бот уточняет"
    contact = brain._contacts(c)
    name = " ".join(filter(None, [tg.client_name(c), contact.get("me_name"), contact.get("me_phone")]))
    town = db.get_setting("delivery_town:" + c) or db.get_city(c)
    lines = [f"📸 Букет · {q['id']}", po.marks(q), f"👤 {name or unknown}",
             f"📍 {town or unknown}", f"📅 {brain._latest_date(msgs) or d.get('дата') or unknown}",
             f"🕐 {brain._latest_time(msgs) or d.get('время') or unknown}",
             f"💰 {q.get('budget') or unknown}", "🌸 " + (" · ".join(q["wishes"]) or unknown),
             "💬 " + q["original"], "📝 " + (" · ".join(q["notes"]) or unknown)]
    tail = []
    if q["phase"] == "revise":
        tail.append("Запрошен новый бюджет")
    if q.get("previous"):
        tail.append("Прежняя цена — " + po.rub(q["previous"]))
    if q.get("price"):
        tail.append(po.TITLES[q["kind"]] + " — " + po.rub(q["price"]))
    if q.get("recheck"):
        tail.append("⚠️ Повторная проверка: наличие, состав и прежняя стоимость")
    if q.get("manual"):
        tail.append("🙋 Диалог ведёт флорист")
    if q.get("pending"):
        tail.append("⚠️ Выше бюджета — " + po.rub(q["pending"]))
    elif q.get("prompt"):
        tail.append("Ожидается стоимость")
    elif q.get("manual"):
        return "\n".join(filter(None, lines)), "\n" + "\n".join(tail)
    elif q["phase"] == "waiting":
        tail.append("Сможем собрать такой букет?")
    elif q["phase"] == "sending":
        tail.append("⚠️ Проверьте отправку в чате")
    else:
        tail.append("Клиент согласен" if q["phase"] == "accepted" else "Предложение отправлено")
    return "\n".join(filter(None, lines)), "\n" + "\n".join(tail)


def render(q):
    body, tail = caption(q)
    return body[:930-len(tail)] + tail


def refresh(q, *, advance=False):
    if advance:
        q["revision"] += 1
    po.save(q)
    for chat, mid in q["refs"]:
        try:
            tg._edit("editMessageCaption", chat_id=chat, message_id=mid, caption=render(q),
                     reply_markup={"inline_keyboard": buttons(q)})
        except (OSError, ValueError):
            tg.log.warning("Нет подтверждения обновления карточки букета")
    supplements(q)


def supplements(q):
    body, tail = caption(q)
    extra = body[930-len(tail):]
    if extra and extra != q.get("overflow"):
        for chat, mid in q["refs"]:
            for n in range(0, len(extra), 3800):
                tg.send(chat, f"📸 Дополнение {q['id']}\n" + extra[n:n+3800], reply_to_message_id=mid)
        q["overflow"] = extra
        po.save(q)


def start(c, photo, rec):
    q = rec["bouquet"]
    refs = tg.notify_staff_photo(c, photo, render(q), buttons=buttons(q), require_photo=True)
    if not refs:
        return None
    po.invalidate(c)
    db.clear_pending_order(c)
    for key in ("summary_sent", "summary_display", "upsize", "photo_retry", "album_all", "shown"):
        db.del_setting(f"{key}:{c}")
    q["refs"] = refs
    po.save(q)
    db.set_setting("chosen:" + c, "photo:" + q["id"])
    db.set_setting("photo_item:" + c, po.TITLES["same"])
    supplements(q)
    return q["id"]


def say(c, text, send):
    if not text or db.is_paused(c):
        return False
    pending = db.get_pending_order(c) if text.endswith("Всё верно?") else None
    summary = brain._order_summary(pending) if pending else ""
    showing = summary and text.endswith(summary)
    if showing:
        db.del_setting("summary_sent:" + c)
        db.del_setting("summary_display:" + c)
    try:
        delivered = send(c, text)
    except (OSError, ValueError):
        if not showing:
            raise
        delivered = False
    if delivered is not False and (not showing or bool(delivered)):
        db.add_message(c, "assistant", text)
        if showing:
            db.set_setting("summary_sent:" + c, summary)
            db.set_setting("summary_display:" + c, text)
            db.set_setting("summary_previous:" + c, summary)
            db.set_setting("lastq:" + c, "Всё верно?")
        return True
    if showing:
        try:
            send(c, "Не удалось отправить итог. Напишите «повторить итог» 🌸")
        except (OSError, ValueError):
            pass
    return False


RECHECK_SEC = 2 * 60 * 60
RECHECK_NOTICE = "Уточню у флориста, остались ли нужные цветы в наличии и актуальна ли прежняя стоимость 🌸"
RECHECK_WAIT = "Данные сохранила 🌸 Сначала дождёмся повторной проверки наличия и стоимости флористом."
RECHECK_OK = "Флорист подтвердил: цветы в наличии, состав и стоимость актуальны 🌸"


def clear_recheck(q):
    for key in ("recheck", "recheck_alerted", "recheck_final", "recheck_due"):
        q.pop(key, None)


def action_text(text):
    """Explicit cancellation/switch must not be confused with rejecting the catalogue."""
    return re.sub(r"\bне\s+(?:(?:хочу|надо|нужно|буду|выбираю|беру)\s+)?(?:букет\w*\s+)?из каталога\b", "", text)


def cancellation(q, t, action):
    return bool((q["phase"] == "offered" and re.fullmatch(r"нет(?:,? спасибо)?|не подходит|отказываюсь", t))
                or (po.CANCEL.search(action) and not re.search(
                    r"замен|дороже|менять|открытк|доставк|фото|самовывоз|упаковк", action)))


def observe_return(q, text, send, *, continuing=True, final_confirmation=False):
    """On a real client turn only; no scheduler or changes to payment/order rules.

    The stored last contact and offer timestamps survive restarts. For pre-release
    quotes use only a known current-dialogue timestamp; never guess one.
    """
    c = q["client"]
    if (q.get("manual") or db.is_paused(c) or db.get_setting("active_order:" + c)
            or q["phase"] not in ("offered", "accepted") or not q.get("price")):
        return
    now = _now()
    previous = max(q.get("confirmed_at", 0), q.get("contact_at", 0), db.last_message_at(c))
    q["contact_at"] = now
    if previous > 0 and now - previous >= RECHECK_SEC:
        q["recheck_due"] = True
    t = text.lower().strip(" .!?")
    action = action_text(t)
    _, limit = po.budget(text)
    if (not continuing or cancellation(q, t, action) or
            re.search(r"из каталога|выбираю №|покажите каталог", action) or po.OTHER.search(t)
            or resize_request(t, q["phase"]) or po.EXPENSIVE.search(t)
            or (limit and limit < q["price"] and q["phase"] == "offered")):
        po.save(q)
        return
    started = not q.get("recheck") and q.get("recheck_due")
    if started:
        q.pop("recheck_due", None)
        q.update(recheck=True, recheck_alerted=[])
        # Save before Telegram operations so even a failed notification cannot release the old offer.
        refresh(q, advance=True)
    else:
        po.save(q)
    if not q.get("recheck"):
        return
    # Notify once per original florist card. Failed sends can be retried on a later
    # client turn; no new quote/card and no client reminders while absent.
    alerted = q.setdefault("recheck_alerted", [])
    for chat, mid in q["refs"]:
        ref = [str(chat), mid]
        if ref not in alerted:
            try:
                sent = tg.send(chat,
                    "⏳ Клиент вернулся после паузы. Проверьте наличие цветов, состав и прежнюю стоимость. "
                    "Если всё актуально, подтвердите в карточке. Если нет — «Отвечу сам» и предложите замену.",
                    reply_to_message_id=mid)
            except (OSError, ValueError):
                # Transport timeout is ambiguous: the notice may have arrived.
                # Keep the original card in recheck state; do not resend this
                # alert blindly. A definite API rejection can be retried.
                tg.log.warning("Отправка уведомления о повторной проверке не подтверждена")
                alerted.append(ref)
                po.save(q)
                continue
            if sent:
                alerted.append(ref)
                po.save(q)
    if started and not final_confirmation:
        # A status notice is not a new dialogue prompt: retain the previous
        # unanswered city/way/photo/checkout question for numeric replies.
        try:
            send(c, RECHECK_NOTICE)
        except (OSError, ValueError):
            tg.log.warning("Не удалось подтвердить отправку сообщения о повторной проверке")


def confirm_stock(q, send):
    c = q["client"]
    if (not q.get("recheck") or q.get("manual") or db.is_paused(c)
            or db.get_setting("active_order:" + c) or q["phase"] not in ("offered", "accepted")
            or not q.get("price")):
        return STALE
    held = q.get("recheck_final")
    clear_recheck(q)
    q["confirmed_at"] = _now()
    refresh(q, advance=True)
    # Do not replace the preceding question or manufacture checkout consent.
    # An unchanged quote keeps its original acceptance, price and composition.
    try:
        delivered = send(c, RECHECK_OK + (" Подтвердите, пожалуйста, итог заказа." if held and
                                          db.get_setting("summary_sent:" + c) else ""))
    except (OSError, ValueError):
        delivered = False
    return ("Повторная проверка завершена." if delivered is not False else
            "Проверка сохранена, но уведомление клиенту не подтверждено.")


# Form 11: the old prompt is an internal signal, not another confirmation.
PRE_SUMMARY = re.compile(
    r"напишите\s+[«„\"']?да[»“\"']?\s*[,—–-]\s*пришлю итог|"
    r"показать (?:вам )?итог заказа\?|перейд[её]м к итоговому подтверждению\?|"
    r"проверим итог заказа\?", re.I)


def checkout(q):
    """Prepare the current offer's summary using the same completeness gate as final checkout."""
    c = q["client"]
    if q["phase"] != "accepted" or not q.get("price") or db.get_setting("cardstep:" + c):
        return None, ""
    known = brain._known_order(c)
    msgs = [m["content"] for m in db.history(c, 1000) if m["role"] == "user"]
    city = db.get_city(c)
    if brain._pickup_from_messages(msgs):
        known.update(получение="самовывоз", адрес=db.get_setting("pickup_shop:" + c))
    elif any("доставк" in m.lower() for m in msgs):
        known["получение"] = "доставка"
    brain._apply_client_state(known, c, city)
    missing = brain._order_missing(known, "\n".join(msgs), c)
    if missing:
        db.del_setting("summary_sent:" + c)
        db.del_setting("summary_display:" + c)
        if missing == brain.CARD_ASK_Q:
            missing = missing.format(min=min((x["price"] for x in brain.catalog.cards(city)), default=50))
        elif missing == brain.CARD_PICK_Q:
            # Re-enter the existing card selection flow instead of promising an unseen photo.
            missing = "Уточните, пожалуйста, какую открытку хотите добавить 🌸"
        return None, missing
    db.set_pending_order(c, known)
    return known, brain._order_summary(known)


def summary(c, text):
    """Support clients still replying to the old prompt after an update."""
    if not brain.CONFIRM_YES_RE.fullmatch(text.strip(" .!")):
        return None
    if not PRE_SUMMARY.search(brain._last_bot_text(c, "")):
        return None
    q = po.current(c)
    if not q:
        return None
    known, display = checkout(q)
    if not known:
        return None
    db.add_message(c, "user", text)
    db.add_message(c, "assistant", display)
    return brain.Reply(text=display, city=db.get_city(c))


def next_step(q):
    c = q["client"]
    if q.get("view"):
        return po.OPTIONS
    if q["phase"] == "offered":
        return "Рассмотрели бы такой вариант?" if q["kind"] == "similar" else "Оформим заказ?"
    if q["phase"] == "revise":
        return po.REVISE
    if q["phase"] == "waiting":
        if not q.get("budget") and not q.get("asked_budget"):
            q["asked_budget"] = True
            return po.BUDGET
        if not q["wishes"] and not q.get("asked_wish"):
            q["asked_wish"] = True
            return po.WISH
    if db.get_setting("cardstep:" + c) and db.get_setting("lastq:" + c):
        return db.get_setting("lastq:" + c)
    question = (brain._continue_known_way(c, db.get_city(c)) if brain._latest_date(users(c)) else "")
    question = question or brain._next_question(users(c), db.get_city(c), brain._known_order(c))
    if q["phase"] == "accepted":
        known, prompt = checkout(q)
        if known:
            return prompt
        if question and question != brain.ALMOST_DONE_Q:
            db.set_setting("lastq:" + c, question)
            return question
        if prompt:
            db.set_setting("lastq:" + c, prompt)
            return prompt
        return "Уточните, пожалуйста, недостающие данные заказа 🌸"
    if question and question != brain.ALMOST_DONE_Q:
        db.set_setting("lastq:" + c, question)
        return question
    return "Дождёмся расчёта флориста 🌸"


def resume(q, send):
    c = q["client"]
    q["manual"] = False
    q.pop("prompt", None)
    db.del_setting("photo_manual:" + c)
    db.resume(c)
    question = next_step(q)
    refresh(q, advance=True)
    say(c, question, send)
    return "Бот снова ведёт клиента."


def prompt(q, chat, user, action):
    text = ("Напишите согласованную стоимость и, при необходимости, состав через точку с запятой. "
            "Например, 3500; белые розы. Для отмены — /cancel." if action == "update" else po.PRICE)
    mid = next(m for h, m in q["refs"] if str(h) == str(chat))
    msg = tg.send(chat, text, reply_to_message_id=mid,
                  reply_markup={"force_reply": True, "input_field_placeholder": "Сумма или /cancel"})
    if not msg:
        return "Не удалось запросить цену. Повторите."
    ref = f"bqreply:{chat}:{msg['message_id']}"
    db.set_setting(ref, q["id"])
    q.update(prompt=ref, owner=str(user), action=action, pending=None)
    refresh(q, advance=True)
    return "Ответьте на запрос суммы."


def submit(q, amount, send, confirmed=False):
    c = q["client"]
    if not confirmed and q.get("limit") and amount > q["limit"]:
        q["pending"] = amount
        refresh(q, advance=True)
        return "⚠️ Цена превышает бюджет. Исправьте или подтвердите сумму в карточке."
    action = q["action"]
    rechecking = q.get("recheck")
    clear_recheck(q)
    q["confirmed_at"] = _now()
    q.update(price=amount, kind="manual" if action == "update" else action, prompt=None, pending=None)
    db.clear_pending_order(c)
    db.del_setting("summary_sent:" + c)
    if action == "update":
        q["phase"] = "accepted"
        if q.get("detail"):
            if rechecking and q.get("before") and q["detail"] != q.get("composition"):
                q["approved"] = False
            q["composition"] = q["detail"]
            q["wishes"].append(q["detail"])
        refresh(q, advance=True)
        return "Договорённости сохранены."
    # Persist before network I/O. A timeout does not prove that Telegram did not deliver.
    q["phase"] = "sending"
    po.save(q)
    try:
        delivered = say(c, po.offer(q), send)
    except (OSError, ValueError):
        delivered = False
    if delivered:
        q["phase"] = "offered"
    refresh(q, advance=True)
    return "Предложение отправлено." if q["phase"] == "offered" else "Проверьте отправку в чате."


STALE = "Карточка устарела или уже обработана."


def handle(qid, locks, send, chat, user, mid, *, text=None, action=None, revision=None):
    raw = db.get_setting("bouquet:" + qid)
    if not raw:
        return STALE
    c = json.loads(raw)["client"]
    with locks[c]:
        q = po.current(c)
        if not q or q["id"] != qid:
            return STALE
        if text is not None:
            if (q.get("prompt") != f"bqreply:{chat}:{mid}" or q.get("owner") != str(user)
                    or q.get("pending") or db.is_paused(c) != bool(q.get("manual"))):
                return STALE
            if text.strip().lower() not in ("/cancel", "отмена"):
                value, _, detail = text.partition(";") if q["action"] == "update" else (text, "", "")
                amount = po.price(value)
                if amount is None:
                    return prompt(q, chat, user, q["action"])
                q["detail"] = detail.strip()
                return submit(q, amount, send)
            action = "cancel"
        else:
            if str(q["revision"]) != revision or [str(chat), mid] not in [
                    [str(h), m] for h, m in q["refs"] + q.get("alerts", [])]:
                return STALE
        if action == "stock_ok":
            if [str(chat), mid] not in [[str(h), m] for h, m in q["refs"]]:
                return STALE
            return confirm_stock(q, send)
        if action == "agreed" and q.get("before") and not q.get("approved"):
            q["approved"] = True
        elif action == "take" and not q.get("manual"):
            q.update(manual=True, prompt=None, pending=None)
            db.set_setting("photo_manual:" + c, qid)
            db.pause(c, float("inf"))
        elif action == "resume" and q.get("manual"):
            return resume(q, send)
        elif action == "update" and q.get("manual"):
            return prompt(q, chat, user, action)
        elif q.get("prompt") and str(user) == q["owner"]:
            if action == "approve" and q.get("pending"):
                if db.is_paused(c) != bool(q.get("manual")):
                    return STALE
                return submit(q, q["pending"], send, confirmed=True)
            if action == "correct":
                return prompt(q, chat, user, q["action"])
            if action != "cancel":
                return STALE
            q.update(prompt=None, pending=None)
        elif (action in ("same", "similar") and q["phase"] == "waiting" and not q.get("prompt")
              and not db.is_paused(c)):
            return prompt(q, chat, user, action)
        else:
            return STALE
        refresh(q, advance=True)
        return "Карточка обновлена."


def view_choice(text, choosing=False):
    t = text.lower().strip(" .!?")
    if choosing and t in ("1", "первый", "первое", "2", "второй", "второе"):
        return "ready" if t in ("1", "первый", "первое") else "before"
    if not choosing and not re.search(r"фото|покаж|посмотр|увидеть|выглядеть|согласовать букет", t):
        return ""
    if not choosing and not re.search(r"покаж|пришл|скин|можно|хочу фото|посмотр|увидеть|выглядеть|согласовать|^фото|до сбор", t):
        return ""
    if re.search(r"до сбор|перед сбор|несобран|подобранн|состав|замен|фото(?:графию)? цветов", t):
        return "before"
    if re.search(r"готов|после сбор|собранн", t):
        return "ready"
    if re.search(r"пришл|покаж|посмотр|увидеть|выглядеть|согласовать букет|можно фото|хочу фото|^фото$", t):
        return "view"
    return ""


def request_view(q, choice):
    q["view"] = choice == "view"
    if choice == "view":
        return po.OPTIONS
    if choice == "ready":
        q["ready"] = True
        return po.READY
    if not q.get("before") or q.get("approved") or not q.get("alerts"):
        q.update(before=True, approved=False)
        po.save(q)
        refs = []
        for chat, mid in q["refs"]:
            msg = tg.send(chat, po.NOTICE, reply_to_message_id=mid,
                          reply_markup={"inline_keyboard": [[{"text": po.MAIN[2][1],
                                         "callback_data": f"bq:take:{q['id']}:{q['revision']}"}]]})
            if msg:
                refs.append((chat, msg["message_id"]))
        q["alerts"] = refs
    return po.BEFORE


# Size changes to the current photo bouquet require a fresh florist quote.
# Avoid treating a checkout answer (e.g. delivery time) as a budget.
_RESIZE_WORD = re.compile(r"\b(?:побольше|поменьше|попышнее|пышнее|поскромнее|скромнее)\b", re.I)
_RESIZE_CONTEXT = re.compile(r"\b(?:сдела\w*|собра\w*|букет\w*|цвет\w*|его|такой же)\b", re.I)
_RESIZE_VERB = re.compile(r"\b(?:увелич\w*|уменьш\w*)\s+(?:его|букет\w*|до\s+\d)", re.I)
_AMOUNT = r"(?:\d{1,2}\s*(?:[кk]|тыс\w*)|\d{1,3}(?:[ \u00a0]\d{3})|\d{3,7})(?:\s*(?:₽|руб\w*\.?))?"
_NEW_TARGET = re.compile(rf"\bна\s+{_AMOUNT}(?![\dа-яa-z:/.-])", re.I)
_TARGET_ONLY = re.compile(rf"(?:давайте\s+)?на\s+{_AMOUNT}[.!? ]*", re.I)


def resize_request(text, phase):
    if phase == "offered" and (_TARGET_ONLY.fullmatch(text) or re.fullmatch(
            r"(?:давайте |(?:а )?можно |хочу )?(?:побольше|поменьше|попышнее|пышнее|поскромнее|скромнее)(?:,? пожалуйста)?",
            text)):
        return True
    return bool((_RESIZE_WORD.search(text) and _RESIZE_CONTEXT.search(text))
                or _RESIZE_VERB.search(text))


def revision_budget(text, label, limit):
    # “На 5к” is a target, not a maximum or a florist-approved price.
    target = text.strip(" .!?")
    if (not label or label == "Рассчитать как на фото") and (
            _NEW_TARGET.search(target) or _TARGET_ONLY.fullmatch(target)):
        return text, None
    if limit and re.search(r"\b(?:где-то|примерно|около)\b", text, re.I) and not re.search(
            r"\b(?:до|не дороже|не больше|максимум)\b", text, re.I):
        return label, None
    return label, limit


def notify_revision(q):
    """Notify the original florist card, never pause the client or make a new card."""
    count = q.get("revisions", 0)
    note = "Новый бюджет клиента для пересчёта: " + q["budget"]
    if q.get("previous"):
        note += "\nПрежняя цена — " + po.rub(q["previous"])
    note += "\nМожно указать новую стоимость в карточке или нажать «Отвечу сам»."
    notified = q.setdefault("revision_help_alerted", [])
    delivered = False
    for chat, mid in q["refs"]:
        ref = [str(chat), mid]
        offer_help = count >= 3 and ref not in notified
        text = note
        if offer_help:
            text += "\n⚠️ Клиент несколько раз запросил пересчёт букета. Возможно, потребуется ваша помощь."
            # An ambiguous transport failure must not resend a help alert.
            notified.append(ref)
            po.save(q)
        try:
            sent = tg.send(chat, text, reply_to_message_id=mid)
            delivered = bool(sent) or delivered
            if offer_help and not sent:  # definite rejection: permit a later retry
                notified.remove(ref)
                po.save(q)
        except (OSError, ValueError):
            tg.log.warning("Не удалось подтвердить уведомление о пересчёте")
    return delivered


def delivery_objection(text):
    return bool(re.search(r"\bдоставк\w*\b", text, re.I) and re.search(
        r"\b(?:дорог\w*|дешев\w*|подешев\w*)\b", text, re.I))


def turn(q, text, send, quote=""):
    """Consume only photo-specific turns. Ordinary checkout still uses brain.respond."""
    c = q["client"]
    t = text.lower().strip(" .!?")
    # A refusal of the catalogue is not a refusal of the customer's photo.
    # Only the remaining text may request a switch or cancellation.
    action = action_text(t)
    rejects_catalogue = action != t
    if cancellation(q, t, action):
        po.invalidate(c)
        db.add_message(c, "user", text)
        say(c, "Хорошо, этот вариант отложим 🌸", send)
        return True
    if re.search(r"из каталога|выбираю №|покажите каталог", action):
        po.invalidate(c)
        return False
    last = brain._last_bot_text(c, "")
    choice = view_choice(text, q.get("view"))
    if not quote and not choice and not q.get("view") and brain._ambiguous_budget_answer(text, last):
        db.add_message(c, "user", text)
        if say(c, brain.BUDGET_CLARIFY, send):
            db.set_setting(f"lastq:{c}", brain.BUDGET_CLARIFY)
        return True
    label, limit = po.budget(text)
    phase = q["phase"]
    resize = phase in ("offered", "accepted", "revise") and resize_request(t, phase)
    if resize or phase == "revise":
        label, limit = revision_budget(text, label, limit)
    reply = ""
    if not choice and phase in ("offered", "accepted", "revise") and delivery_objection(t):
        # A delivery objection may not become the budget of the bouquet.
        db.add_message(c, "user", text)
        if text not in q["notes"]:
            q["notes"].append(text)
        refresh(q)
        say(c, "Уточните, пожалуйста, вы хотите пересчитать стоимость букета или обсудить стоимость доставки? 🌸", send)
        return True
    if choice:
        reply = request_view(q, choice)
    elif q.get("view") and t.isdigit():
        reply = po.OPTIONS
    elif phase in ("offered", "accepted", "revise") and (resize or po.EXPENSIVE.search(t) or
            (phase == "revise" and label) or (limit and limit < q["price"] and phase == "offered")):
        clear_recheck(q)  # a fresh florist quote supersedes the stock check
        db.clear_pending_order(c)
        db.del_setting("summary_sent:" + c)
        db.del_setting("summary_display:" + c)
        if resize:
            if text not in q["wishes"]:
                q["wishes"].append(text)
            q["approved"] = False
        if not label:
            q["phase"] = "revise"
            reply = po.REVISE
        else:
            q.update(phase="waiting", previous=q["price"], price=None, approved=False, budget=label, limit=limit,
                     revisions=q.get("revisions", 0) + 1)
            reply = "Передам флористу новый бюджет для пересчёта 🌸"
    elif phase == "offered" and not rejects_catalogue and re.match(r"^(да\b|соглас|ок\b|оформ|подойд[её]т|устраивает|беру|давайте|хорошо|подходит)", t):
        q["phase"] = "accepted"
    elif re.search(r"каки|чем|како|перечисл|назван|из чего|уточн|замените|поменя|скорректир|обязательн", t) and re.search(
            r"размер|цвет|состав|замен|букет|роз|пион|вместо|диаметр", t):
        if q.get("before"):
            q["approved"] = False
        for chat, mid in q["refs"]:
            tg.send(chat, "Уточнение по букету\n" + text[:3800], reply_to_message_id=mid)
        reply = "Уточню у флориста 🌸"
    elif rejects_catalogue:
        # Keep the existing quote; capture other facts before choosing the next prompt.
        pass
    elif phase == "waiting" and (label or po.PREFERENCE.search(t) or last.endswith((po.WISH, po.BUDGET))):
        if last.endswith(po.WISH) and text not in q["wishes"] and not label:
            q["wishes"].append(text)
    else:
        po.capture(q, text)
        refresh(q)
        return False
    # Do not let a photo-menu digit become a pickup/city answer in checkout history.
    recorded = text
    if choice and t.isdigit():
        recorded = "Выбор фото: " + choice
    elif limit and not re.search(r"₽|руб|ул\.|адрес|дом", text, re.I):
        recorded += " ₽"
    db.add_message(c, "user", recorded)
    if not (choice and t.isdigit()):
        po.capture(q, text)
    if (resize or phase == "revise") and phase != q["phase"] and q["phase"] == "waiting" and label:
        # Keep the revision's budget semantics even if capture recognized a number.
        q.update(budget=label, limit=limit)
    if not reply:
        reply = next_step(q)
        if rejects_catalogue:
            reply = "Поняла, продолжаем с букетом по вашей фотографии 🌸\n\n" + reply
    refresh(q, advance=phase != q["phase"])
    if phase in ("offered", "accepted", "revise") and q["phase"] == "waiting" and label:
        if not notify_revision(q):
            reply = "Новый бюджет сохранила 🌸 Пока не удалось подтвердить уведомление флориста."
    say(c, reply, send)
    return True
