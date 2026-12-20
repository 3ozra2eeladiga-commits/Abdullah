"""Short suggestions while browsing. No changes to the order or the cart."""
import re

from . import db


_WITH = r"с (?:ней|ним|девушкой|женой|мужем|парнем|мамой|подругой)"
_MAKE_UP = re.compile(
    r"(?:(?:привет|здравствуйте|добрый (?:день|вечер)) )?"
    rf"(?:(?:(?:мы (?:{_WITH} )?)?(?:поссорились|поругались)"
    rf"|(?:я )?(?:поссорил|поругал)(?:ся|ась) {_WITH})"
    r"(?: (?:и )?(?:я )?хочу (?:помириться|извиниться))?"
    rf"|(?:я )?хочу помириться(?: {_WITH})?|нужен букет для примирения"
    r"|(?:я )?(?:накосячила? |провинил(?:ся|ась) )?хочу (?:извиниться|попросить прощения))"
)
_UNSURE = re.compile(
    r"(?:ну )?(?:вроде(?: бы)? (?:красиво|нравится|симпатично|неплохо|ничего)"
    r"|красиво но (?:не знаю|сомневаюсь|не уверен[а]?|что-то не то)"
    r"|(?:я )?(?:пока )?(?:сомневаюсь|не уверен[а]?|не могу выбрать|не могу определиться))"
)
_DOUBT = "Может, хочется что-то изменить в букете — взять цветы поярче или, наоборот, понежнее?"
_HEDGE = r"(?:ну )?(?:(?:вроде )?красиво но )?(?:просто )?(?:как-то |что-то )?"
_CONCERNS = (
    (re.compile(_HEDGE + r"(?:(?:слишком|очень|немного) )?(?:дорого|дороговат[оаы]?)"),
     "Если подобрать букет подешевле, что важнее сохранить — сами цветы или оттенки?"),
    (re.compile(_HEDGE + r"(?:(?:слишком|очень) ярк(?:о|ий|ая|ие)|ярковат[оаы]?)"),
     "Давайте поищем что-нибудь поспокойнее. Какие оттенки вам ближе?"),
    (re.compile(_HEDGE + r"(?:(?:(?:я )?(?:не знаю|сомневаюсь|не уверен[а]?|переживаю|боюсь) )?"
                r"понравится ли(?: (?:ей|ему))?|(?:а )?(?:вдруг|боюсь) (?:(?:ей|ему) )?не понравится)"),
     "А какие цветы или оттенки обычно нравятся тому, кому вы дарите букет?"),
)
_OFFER = "Я бы выбрала нежный букет в простой упаковке. Подсказать пару слов для открытки?"
_SHORT = {"да только без пафоса", "да без пафоса", "да только коротко", "да покороче", "да только попроще"}
_YES = {"да", "да давайте", "да пожалуйста", "давай", "давайте", "подскажи", "подскажите",
        "да подскажи", "да подскажите", "хочу", "да хочу"}
_NO = {"нет", "не надо", "нет спасибо", "не надо спасибо", "не нужно", "только цветы"}
_BROWSING = re.compile(
    r"номер фото|какой (?:из |букет |вариант )?(?:вам )?(?:нравится|понравился|приглянулся)"
    r"|удалось что-то подобрать|какие цветы|какой букет|вот (?:букеты|варианты)|этот букет стоит",
    re.I,
)


def empathy_reply(client, city, text):
    """Only unambiguous stand-alone messages, never free-form instructions or notes."""
    if not text or len(text) > 160:
        return None
    phrase = re.sub(r"[\s,.!?…]+", " ", text.casefold()).strip(" 😔🥹🤔🙏😅")
    unsure = _UNSURE.fullmatch(phrase)
    concern = next((answer for pattern, answer in _CONCERNS if pattern.fullmatch(phrase)), None)
    making_up = _MAKE_UP.fullmatch(phrase)
    if not (unsure or concern or making_up or phrase in _YES or phrase in _NO or phrase in _SHORT):
        return None

    from . import brain

    history = db.history(client, 1)
    last = history[-1]["content"] if history and history[-1]["role"] == "assistant" else ""
    offered = last.split("\n")[-1] == _OFFER
    if not (unsure or concern or making_up or offered):
        return None
    if (db.get_pending_order(client) or db.is_paused(client) or brain._active_order(client)
            or any(db.get_setting(f"{key}:{client}") for key in (
                "chosen", "cardstep", "cards_shown", "editorder", "active_order", "ocheck",
                "addons", "wantcard", "cardtext", "summary_sent", "site_preview", "freshask",
                "activeq", "total_search", "winq", "address_edit"))):
        return None
    question = db.get_setting(f"lastq:{client}") or ""
    for prompt in (last, question):
        if prompt and not (prompt.endswith(_OFFER) or prompt == _DOUBT or _BROWSING.search(prompt)
                           or brain.CITY_QUESTION.search(prompt)):
            return None

    photos = db.get_setting(f"photo_batch:{client}") or db.get_setting(f"album_all:{client}")
    if unsure or concern:
        if (city and photos and not offered and not db.get_setting(f"photo_retry:{client}")
                and city == db.get_city(client)):
            if _BROWSING.search(last) or (last == _DOUBT and concern):
                return concern or _DOUBT
        return None
    if making_up:
        if offered or db.get_setting(f"nocard:{client}"):
            return None
        return (brain._intro(text) + "\n" if not last else "") + _OFFER

    # A yes here requests wording only. It never picks a card or records an inscription.
    if phrase in _SHORT:
        prefix = "Можно просто «Прости. Мне очень жаль»."
    elif phrase in _YES:
        prefix = "Можно написать «Мне жаль. Мне важно тебя услышать. Давай поговорим, когда будет удобно»."
    else:
        prefix = "Хорошо, тогда выберем цветы."
    if not city:
        next_step = brain.SHORT_CITY
    elif photos:
        next_step = "Какой букет из подборки вам ближе?"
    elif not brain._latest_date([m["content"] for m in db.history(client, 60) if m["role"] == "user"]):
        next_step = "На какой день нужен букет?"
    else:
        next_step = "Какие цветы вам хотелось бы подарить?"
    return prefix + "\n" + next_step
