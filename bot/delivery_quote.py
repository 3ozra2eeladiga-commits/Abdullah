"""Расчёт доставки в карточке Telegram. Сумма уходит только после явного подтверждения."""
import json
import re
import secrets
import time

from . import brain, db, telegram_bot as tg


def _address(client):
    return str(brain._known_order(client).get("адрес") or db.get_setting(f"addr_base:{client}") or "").strip()


def _route(client, city, dest):
    address = _address(client)
    if address and brain._meaningful(address) and "у получателя" not in address.lower():
        if address.casefold() not in dest.casefold():
            dest = address if dest.casefold() in address.casefold() else f"{dest}, {address}"
    if not re.search(r"\d", dest):
        dest += " (улица и дом пока не указаны)"
    return dest[:350]


def _button(q, label, action):
    return {"text":label, "callback_data":f"fare:{q['id']}:{action}"}


def _start(q):
    return [[_button(q, "💰 Указать стоимость доставки", "open")]]


def _panel(q, draft):
    def btn(label, action):
        return _button(q, label, action)
    shop, amount = draft["shop"], draft["amount"]
    if shop is None:
        return [[btn("🏪 "+a, f"shop{i}")] for i,a in enumerate(q["shops"])] + [[btn("Закрыть","close")]]
    rows = [[btn("🏪 "+q["shops"][shop], "shops")],
            [btn("Сумма — "+(brain._rub(amount) if amount else "… ₽"), "info")]]
    rows.extend([[btn(n,n) for n in group] for group in ("123","456","789")])
    rows.append([btn("Сброс","clear"),btn("0","0"),btn("⌫","back")])
    # Keep the keypad in place. The placeholder cannot submit any amount.
    rows.append([btn("Отправить клиенту · "+(brain._rub(amount) if amount else "… ₽"),
                     f"send{shop}-{amount}" if amount else "info")])
    return rows + [[btn("Отмена","close")]]


def _reference(client, q):
    oid = db.get_setting(f"ocheck:{client}") or db.get_setting(f"active_order:{client}")
    if oid and str(oid).isdigit() and not db.get_setting(f"neworder:{client}"):
        row = db.get_order(int(oid))
        if row and row[0] == client and db.get_setting(f"ostatus:{oid}") not in ("cancel", "cancelled", "done"):
            return f"Заявка №{db.order_no(int(oid))}"
    return "Расчёт №" + q["id"].upper()


def notify(client, dest, label, question):
    city = db.get_city(client)
    shops = [a for a,_ in brain._city_shops(city)]
    if not shops:
        return False
    q = dict(id=secrets.token_hex(8), city=city, shops=shops, dest=dest,
             address=_address(client), route=_route(client,city,dest), created=time.time())
    if not q["address"] and brain._has_address([question]) and not brain.PHONE_RE.search(question):
        street = re.search(r"\b(?:ул(?:ица|ицу)?|пер(?:еулок)?|проспект|пр-т|шоссе|бульвар)\.?\s+[^?!\n]{1,90}?\d+[а-яА-Я]?(?:/\d+)?", question, re.I)
        if street:
            town = brain.catalog.nearby_town(question,city) or brain._client_town(client,city)
            q["route"] = town + ", " + street.group(0)
        elif not re.search(r"\d",dest):
            q["route"] = question.strip(" ?")[:200]
    origins = shops[0] if len(shops)==1 else "выберите точку отправления\n" + "\n".join("• "+a for a in shops)
    q["reference"] = _reference(client, q)
    text = (f"🚗 Клиент спрашивает стоимость доставки\n{label}\n{q['reference']}\n\n"
            f"📍 Откуда — {city}, {origins}\n🎯 Куда — {q['route']}\n\n"
            f"«{question[:450]}»\n\nНажмите «Указать стоимость доставки», "
            + ("выберите магазин, " if len(shops)>1 else "")
            + "наберите сумму и нажмите «Отправить клиенту». Открывать чат клиента не нужно.")
    old = json.loads(db.get_setting(f"fare:{client}") or "{}")
    sent = tg.notify_staff_wait(client,text,buttons=_start(q))
    db.del_setting(f"fare_quote:{client}")
    q["copies"] = [[str(c),m] for c,m in sent or []]
    if not sent:
        return False
    db.set_setting(f"fare:{client}",json.dumps(q,ensure_ascii=False))
    if old and old.get("copies"):
        _finish(client,old,"Маршрут обновлён. Используйте новую карточку.")
    return True


def _finish(client,q,note):
    msgs = json.loads(db.get_setting(f"awaitmsgs:{client}") or "[]")
    answered = [m for m in msgs if [str(m["c"]),m["m"]] in q["copies"]]
    remaining = [m for m in msgs if m not in answered]
    if remaining:
        db.set_setting(f"awaitmsgs:{client}",json.dumps(remaining,ensure_ascii=False))
    else:
        db.del_setting(f"awaitmsgs:{client}")
        db.del_setting(f"await:{client}")
    for c,m in q["copies"]:
        db.del_setting(f"farepad:{c}:{m}")
    tg._edit_msgs(answered,note)


def handle(cq, locks, send, resume=None):
    """Доступ проверен в _handle_callback. Кнопка привязана к чату, сообщению и текущему вопросу."""
    msg = cq.get("message") or {}
    chat, mid = msg.get("chat",{}).get("id"), msg.get("message_id")
    uid = cq["from"]["id"]
    def ack(text=""):
        tg.call("answerCallbackQuery",callback_query_id=cq["id"],text=text)
    client = db.client_for_staff_message(chat,mid)
    parts = cq["data"].split(":")
    if not client or len(parts)!=3:
        return ack("Карточка недоступна")
    _,qid,action = parts
    key = f"farepad:{chat}:{mid}"
    with locks[client]:
        q = json.loads(db.get_setting(f"fare:{client}") or "{}")
        if (q.get("id")!=qid or [str(chat),mid] not in q["copies"] or
                db.get_setting(f"delivq:{client}")!=q["dest"] or q["city"]!=db.get_city(client)
                or time.time()-q["created"]>86400):
            return ack("Этот вопрос уже закрыт или устарел")
        if q.get("sending"):
            return ack("Отправка уже начата. Проверьте переписку перед повтором.")
        if _address(client)!=q["address"] and not brain._is_pickup(client):
            ack("Адрес изменился. Обновляю карточку.")
            notify(client,q["dest"],tg.client_name(client) or tg._client_label(client),"Клиент уточнил адрес доставки")
            return
        d = json.loads(db.get_setting(key) or "{}")
        if d and d.get("owner")!=uid and time.time()-d["ts"]<120:
            return ack("Другой сотрудник вводит сумму")
        if action=="open" or (d and d.get("owner")!=uid):
            d = dict(owner=uid,shop=0 if len(q["shops"])==1 else None,amount="")
        elif not d:
            return ack("Откройте ввод суммы заново")
        elif action=="close":
            d = {}
        elif action=="shops":
            if len(q["shops"])==1:
                return ack("Единственный магазин в городе")
            d.update(shop=None,amount="")
        elif re.fullmatch(r"shop\d+",action) and int(action[4:])<len(q["shops"]):
            d.update(shop=int(action[4:]),amount="")
        elif d["shop"] is None:
            return ack("Сначала выберите магазин")
        elif action=="back":
            d["amount"]=d["amount"][:-1]
        elif action=="clear":
            d["amount"]=""
        elif re.fullmatch("[0-9]",action):
            if len(d["amount"])>=6:
                return ack("Проверьте сумму")
            d["amount"]=str(int(d["amount"]+action))
        elif action.startswith("send"):
            amount,shop=d["amount"],d["shop"]
            if not amount or action!=f"send{shop}-{amount}":
                return ack("Сумма или магазин изменились. Проверьте ещё раз.")
            if _address(client)!=q["address"] or brain._is_pickup(client):
                return ack("Данные доставки изменились. Уточните адрес у клиента.")
            if client.startswith("tgb:") and not tg._biz_conn_id():
                return ack("Нет связи с аккаунтом магазина")
            ack("Отправляю…")
            q["sending"]=True
            db.set_setting(f"fare:{client}",json.dumps(q,ensure_ascii=False))
            text = ("Доставка бесплатная 🌸" if amount=="0" else
                    f"Стоимость доставки — {brain._rub(amount)} 🌸")
            try:
                ok=send(client,text)
            except Exception:
                tg.send(chat,"Не получила подтверждение отправки. Проверьте чат клиента, чтобы не продублировать ответ.")
                return
            if not ok:
                q.pop("sending")
                db.set_setting(f"fare:{client}",json.dumps(q,ensure_ascii=False))
                tg.send(chat,"Не удалось отправить стоимость. Проверьте соединение и повторите отправку в карточке.")
                return
            db.del_setting(f"fare:{client}")
            db.del_setting(f"delivq:{client}")
            db.set_setting(f"fare_quote:{client}",json.dumps(dict(city=q["city"],shop=q["shops"][shop],
                route=q["route"],amount=amount),ensure_ascii=False))
            db.add_message(client,"assistant",text)
            who = tg._staff_name(cq["from"])
            name = tg.client_name(client) or "Имя не указано"
            ref = q.get("reference") or "Расчёт №" + q["id"].upper()
            _finish(client,q,f"✅ {who} · {q['shops'][shop]}\n{ref} · {name}\nКлиенту отправлено — {brain._rub(amount)}")
            if resume:
                resume(client,q["city"],q["dest"],int(amount))
            return
        else:
            return ack("Введите сумму в рублях. 0 — бесплатно.")
        ack()
        if d:
            d["ts"]=time.time()
            db.set_setting(key,json.dumps(d))
        else:
            db.del_setting(key)
        tg.call("editMessageReplyMarkup",chat_id=chat,message_id=mid,
                reply_markup={"inline_keyboard":_panel(q,d) if d else _start(q)})
