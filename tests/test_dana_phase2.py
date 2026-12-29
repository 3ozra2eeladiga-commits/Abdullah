"""Approved stage-two scenarios, with synthetic fixtures and no outbound network."""
import os
import unittest
from unittest.mock import patch
os.environ["DB_PATH"] = ":memory:"
from bot import app, brain as b, db, catalog, telegram_bot as tg
from test_flower_photos import bouquet

CITY = "Пятигорск"

class PhaseTwo(unittest.TestCase):
    def setUp(self):
        self.c = "tg:phase2_" + self._testMethodName
        db.set_city(self.c,CITY)
        p = patch.object(b,"_closed_now_note",return_value="")
        p.start()
        self.addCleanup(p.stop)

    def test_deadline(self):
        db.set_setting("lastq:"+self.c,b.TIME_Q)
        db.set_setting("chosen:"+self.c,"abc123")
        r = b.respond(self.c,"Не позже 14")
        self.assertIn("Со скольки",r.text)
        self.assertFalse(r.order)
        self.assertIn("не менее чем за час",b.respond(self.c,"13:30").text)
        self.assertEqual(b._clarify_checkout(self.c,CITY,"с 12"),"с 12:00 до 14:00")
        self.assertFalse(db.get_setting("deadline_end:"+self.c))

    def test_price_difference(self):
        r=b.respond(self.c,"Почему в Минеральных Водах дороже?")
        self.assertIn("поставщики",r.text)
        self.assertIn("На какую сумму",r.text)
        self.assertEqual(db.get_city(self.c),CITY)

    def test_form16_ambiguous_budget_question_only(self):
        q = "На какую сумму ориентируетесь?"
        for text in ("5", "пятёрка", "5кк"):
            self.assertTrue(b._ambiguous_budget_answer(text, q))
        for text in ("5к", "5,5к", "5000", "5 роз", "дом 5", "в 5"):
            self.assertFalse(b._ambiguous_budget_answer(text, q))
        for other in (b.SHORT_CITY, "Какой номер фото нравится?", "Время доставки?", "Какой магазин?"):
            self.assertFalse(b._ambiguous_budget_answer("5", other))
        db.add_message(self.c, "assistant", q)
        with patch.object(b.llm, "complete") as llm:
            r = b.respond(self.c, "5")
        self.assertEqual(r.text, b.BUDGET_CLARIFY)
        self.assertEqual(db.get_setting("lastq:"+self.c), b.BUDGET_CLARIFY)
        self.assertFalse(r.order or r.photos or db.get_setting("chosen:"+self.c))
        llm.assert_not_called()

    def test_budget_fallback_and_limit(self):
        cc=catalog.Catalog("mock")
        pop=[bouquet(1,2400),bouquet(2,2600)]
        comp=[bouquet(3,2200)]
        cc.sections=[(catalog.SOURCES[1][0],pop),(catalog.SOURCES[3][0],comp)]
        cc.by_code={x["code"]:x for x in pop+comp}
        with patch.dict(b.catalog.by_city,{CITY:cc}):
            r=b._photo_selection(self.c,CITY,"Букет на 2000 рублей")
            self.assertEqual([x["price"] for x in r.photos],[2400,2200])
            r=b._photo_selection(self.c,CITY,"Букеты до 2000 рублей")
            self.assertFalse(r.photos)

    def test_first_greeting_known_city(self):
        r=b.respond(self.c,"Привет")
        self.assertIn(b.DATE_ONLY_Q,r.text)
        self.assertFalse(r.photos)

    def test_two_destinations(self):
        r=b.respond(self.c,"Мне нужно по двум адресам")
        self.assertIn("две отдельные доставки",r.text)
        self.assertFalse(r.order)

    def test_cancel_draft_notifies(self):
        db.set_pending_order(self.c,{"товары":[{"название":"Букет","сумма":2000}]})
        r=b.respond(self.c,"Отмените заказ")
        self.assertIn("отказаться",r.staff_note)
        self.assertTrue(db.get_pending_order(self.c))

    def test_photo_failure_help(self):
        cc=catalog.Catalog("mock")
        with patch.dict(b.catalog.by_city,{CITY:cc}):
            text=app._photo_problem(self.c)
        self.assertIn("https://naromashke.ru/bouquets",text)
        self.assertIn("помогу подобрать",text)

    def test_voice_unclear(self):
        with patch.object(tg,"call",return_value={"file_path":"x"}), patch.object(tg.requests,"get"), patch.object(tg.speech,"recognize_ogg",return_value=""), patch.object(tg.llm,"note_diag"):
            text,err=tg._recognize_voice({"file_id":"x","duration":5})
        self.assertFalse(text)
        self.assertIn("напишите",err.lower())
        self.assertNotIn("повторите",err.lower())

    def test_urgent_reminders(self):
        urgent=db.save_order(self.c,{"_срочно":True,"получение":"доставка"})
        normal=db.save_order(self.c,{"получение":"доставка"})
        for oid in (urgent,normal): db.set_setting("ostatus:"+str(oid),"check")
        with patch.object(tg,"quiet_now",return_value=False),patch.object(app.time,"time",return_value=1000),patch.object(db,"recent_orders",return_value=[(urgent,self.c,{"_срочно":True,"получение":"доставка"},700),(normal,self.c,{"получение":"доставка"},700)]),patch.object(tg,"notify_staff") as notify,patch.object(tg,"ring"):
            app._remind_unchecked()
        notify.assert_called_once()
        self.assertEqual(db.get_setting("oremind:"+str(urgent)),"1")
        self.assertFalse(db.get_setting("oremind:"+str(normal)))
