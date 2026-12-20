"""Regression tests for checkout without customer selection."""
import os
import json
import datetime
import unittest
from unittest.mock import patch
os.environ["DB_PATH"] = ":memory:"
from bot import brain as b, db, app

class SelectionGuard(unittest.TestCase):
    def setUp(self):
        self.c = "tg:selection_" + self._testMethodName
        city = "Пятигорск"
        db.set_city(self.c, city)
        shop = b._shop_full(b._city_shops(city)[0][0])
        db.set_setting("pickup_shop:"+self.c, shop)
        db.set_setting("asap:"+self.c, "1")
        db.set_setting("nocard:"+self.c, "1")
        self.o = {"товары":[{"название":"Композиция №960 New Year","цена_за_шт":1899,"кол-во":1,"сумма":1899}],
                  "город":city,"получение":"самовывоз","адрес":shop,"дата":"сегодня",
                  "время":"как можно скорее","заказчик":"Анна, 89000000000","открытка":"нет","сумма_товаров":1899}
        for t in ["Пт","Пять","1","Сегодня","Я сам заберу осталось 30 минут","1","Анна 89000000000","Нет"]:
            db.add_message(self.c,"user",t)
        db.add_message(self.c,"assistant",b.CARD_ASK_Q.format(min=50))
        clock=self.enterContext(patch.object(b.datetime,"datetime",wraps=b.datetime.datetime))
        clock.now.return_value=datetime.datetime(2026,12,20,21,40,tzinfo=b._MSK)
        self.enterContext(patch.object(b,"_closed_now_note",return_value=""))
        self.enterContext(patch.object(b.llm,"complete",return_value="[ЗАКАЗ]"+json.dumps(self.o,ensure_ascii=False)+"[/ЗАКАЗ]"))

    def test_model_invented_item(self):
        r=b.respond(self.c,"Нет")
        self.assertRegex(r.text.lower(),"цвет|букет|вариант")
        self.assertNotIn("960",r.text)
        self.assertFalse(r.order)
        self.assertFalse(db.get_pending_order(self.c))
        self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_repeat_invented_summary(self):
        db.set_pending_order(self.c,self.o)
        r=b.respond(self.c,"Повторить итог")
        self.assertNotIn("960",r.text)
        self.assertRegex(r.text.lower(),"цвет|букет|вариант")
        self.assertFalse(db.get_pending_order(self.c))

    def test_confirm_invented_summary(self):
        db.set_pending_order(self.c,self.o)
        shown=b._order_summary(self.o)
        self.assertIsNone(app._confirm_summary(self.c,"да",shown))


    def test_staff_never_gets_unselected_order(self):
        db.set_pending_order(self.c,self.o)
        db.set_setting("summary_sent:"+self.c,b._order_summary(self.o))
        with patch.object(app.telegram_bot,"call",return_value={"message_id":1}), \
                patch.object(app.telegram_bot,"notify_staff_order") as staff, \
                patch.object(db,"save_order") as save, patch.object(app.threading,"Timer"):
            app.deliver(self.c,"Да")
            save.assert_not_called()
            staff.assert_not_called()
        self.assertFalse(db.get_pending_order(self.c))

    def test_explicit_choice_allows_existing_order_checks(self):
        db.set_setting("chosen:"+self.c,"abc123")
        users="Самовывоз сегодня как можно скорее Анна 89000000000 без открытки"
        self.assertEqual(b._order_missing(self.o,users,self.c),b._order_missing(self.o,users))

    def test_premature_contact_question_redirects_to_selection(self):
        with patch.object(b,"_respond_flow",return_value=b.Reply(text=b.PICKUP_CONTACT_Q,city="Пятигорск")):
            r=b.respond(self.c,"1")
        self.assertIn("цветы",r.text.lower())
        self.assertFalse(db.get_setting("chosen:"+self.c))
        self.assertFalse(r.order)

    def test_shop_number_not_a_bouquet_number(self):
        db.set_setting("album_all:"+self.c,"abc123,abc456")
        db.add_message(self.c,"assistant",b.PICKUP_Q_HEAD+"\n1 — Магазин\n2 — Магазин")
        db.set_setting("lastq:"+self.c,b.PICKUP_Q_HEAD)
        self.assertEqual(b._picked_by_digit(self.c,"1","Пятигорск"),[])
