"""Short clarifications when a customer mentions work or a surprise delivery."""
import json
import re

from . import db


ASK = "Как сохранить сюрприз? Сначала написать вам в этот чат или можно позвонить получателю, не упоминая цветы?"
CLARIFY = "Кому сначала написать или позвонить? Напишите «мне в чат» или «можно позвонить получателю»."
NOTES = {"chat": "Сначала написать заказчику в чат. До согласования с ним не связываться с получателем.",
         "recipient": "При звонке получателю не упоминать цветы, это сюрприз."}
_WORK = re.compile(r"(?:она|он|получатель|получательница|девушка) (?:сейчас |ещ[её] )?на работе")
_GIFT = re.compile(r"(?:(?:я )?не хочу (?:испортить|раскрывать) сюрприз|это сюрприз|хочу сделать сюрприз)")
_CHAT = re.compile(r"(?:(?:напишите |пишите )?(?:сначала |сперва |только )?|(?:сначала |сперва |только )(?:напишите |пишите ))мне(?: в чат| сюда)?")
_CALL = re.compile(r"(?:можно (?:позвонить|звонить)|позвоните|звоните)( ей| ему| получателю)?")
_NO_CALL = re.compile(
    r"(?:(?:ей|ему|получателю) (?:пока )?не (?:звоните|надо звонить|нужно звонить|звонить)"
    r"|(?:пока )?не звоните (?:пока )?(?:ей|ему|получателю)|не (?:надо|нужно) (?:ей|ему|получателю) звонить)"
    r"(?: (?:сначала |только )?(?:напишите )?мне(?: в чат| сюда)?)?")


def _preference(phrase, awaiting):
    """Keep negations and question marks. Do not infer consent from a substring."""
    clause = re.sub(r"[,!.:]+\s*", " ", phrase).strip()
    clause, inline = re.subn("^" + _GIFT.pattern + " ", "", clause, count=1)
    negative = clause.startswith("нет ")
    clause = re.sub(r"^(?:нет |(?:я )?передумала? )?(?:лучше |вс[её][- ]таки )?", "", clause)
    if _NO_CALL.fullmatch(clause):
        return "hold", inline
    if _CHAT.fullmatch(clause):
        if awaiting or re.search(r"в чат|сюда|пишите", clause):
            return "chat", inline
        return ("ask" if inline else None), inline
    call = re.sub(r" (?:но |только )?не (?:говорите (?:про цветы|о цветах)|упоминайте цветы)$", "", clause)
    match = _CALL.fullmatch(call.removesuffix("?"))
    if match:
        if negative or "?" in clause or not (awaiting or match[1]):
            return "ask", inline
        return "recipient", inline
    return None, False


def clarify(client, city, text):
    from . import brain as b
    if not city or not text or len(text) > 250:
        return None
    phrase = " ".join(text.casefold().split()).strip(" .!,")
    work, gift = _WORK.fullmatch(phrase), _GIFT.fullmatch(phrase)
    last = db.get_setting(f"lastq:{client}")
    awaiting = last in (ASK, CLARIFY) and b._last_bot_text(client, "") in (ASK, CLARIFY)
    role, inline = _preference(phrase, awaiting)
    if not (work or gift or awaiting or inline or role and b._contacts(client).get("gift_contact")):
        return None
    if (b._is_pickup(client) or db.get_pending_order(client)
            or any(db.get_setting(f"{k}:{client}") for k in (
                "active_order", "ocheck", "editorder", "cardstep", "recipient_check", "address_edit"))):
        return None
    users = [m["content"] for m in db.history(client, 80) if m["role"] == "user"]
    known = b._known_order(client)
    if known.get("получение") != "доставка" and not any(re.search(r"\bдоставк[ау]\b", m, re.I) for m in users):
        return None

    def say(message, question=""):
        db.add_message(client, "user", text)
        db.add_message(client, "assistant", message)
        if question:
            db.set_setting(f"lastq:{client}", question)
        return b.Reply(text=message, city=city)

    if work:
        if known.get("_время_у_получателя"):
            hours = db.get_setting(f"recipient_hours:{client}")
            if hours:
                return say(f"Для звонка уже указано «{hours}». Если это неудобно, напишите другое время.")
            return say(b._CALL_Q, b._CALL_Q)
        interval = b._latest_time(users)
        if b._time_span(interval) and not b._span_error(b._time_span(interval), city):
            return say(f"Вы указали {interval}. Если удобнее после работы, напишите другой интервал 🌸")
        if not b._latest_date(users):
            return say("На какой день и в какой интервал удобнее вручить букет? Можно после работы 🌸", b.DATE_Q)
        return say("В какой интервал удобнее вручить букет? Можно после работы. На доставку нужен хотя бы час 🌸",
                   b.TIME_Q)
    if gift:
        return say(ASK, ASK)
    if role == "ask" or awaiting and phrase in ("да", "нет", "хорошо", "ага", "можно"):
        return say(CLARIFY, CLARIFY)
    if not role:
        return None
    contacts = b._contacts(client)
    contacts["gift_contact"] = "chat" if role == "hold" else role
    db.set_setting(f"contacts:{client}", json.dumps(contacts, ensure_ascii=False))
    answer = ("Отмечу, что сначала нужно написать вам сюда." if role == "chat"
              else "Отмечу, что при звонке получателю нельзя упоминать цветы.")
    if role == "hold":
        answer = "Получателю пока не звоним. Если понадобится уточнение, сначала напишем вам сюда."
    if last in (b.TIME_Q, b.DATE_Q, b.ADDRESS_Q):
        q = last
    else:
        q = (b._next_question(users, city, known) if known.get("_выбран")
             else b._browse_prompt(client, city, users))
    return say(answer + "\n" + q, q)
