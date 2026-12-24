"""Проверка кнопок без реальных запросов в Telegram."""
import json
import os
import unittest
from unittest.mock import patch
from contextlib import ExitStack

os.environ["DB_PATH"] = ":memory:"
from bot import app, db, brain, config, delivery_quote as fee, telegram_bot as tg


class Quote(unittest.TestCase):
    def test_receipt_identifies_client_order_and_amount(self):
        oid=db.save_order(self.c,{})
        db.set_setting("active_order:"+self.c,str(oid))
        db.set_setting("tgname:"+self.c,"Тест")
        self.start()
        self.amount()
        self.click("send1-1500")
        receipts=[k["text"] for m,k in self.events if m=="editMessageText"]
        self.assertEqual(len(receipts),2)
        for receipt in receipts:
            for part in ("Тест",f"Заявка №{db.order_no(oid)}","1 500 ₽"):
                self.assertIn(part,receipt)

    def test_quote_without_own_order(self):
        db.set_setting("active_order:"+self.c,str(db.save_order("other",{})))
        self.start()
        self.amount()
        self.click("send1-1500")
        receipt=next(k["text"] for m,k in self.events if m=="editMessageText")
        self.assertIn("Расчёт №"+self.q["id"].upper(),receipt)

    def setUp(self):
        self.c = "tgb:" + self._testMethodName
        self.staff = "501"
        self.events = []
        self.failure = False
        self.i = 700
        db.set_city(self.c,"Пятигорск")
        stack=ExitStack()
        self.addCleanup(stack.close)
        for p in (patch.object(config,"is_staff",side_effect=lambda u:u in (501,502)),
                  patch.object(tg,"staff_chats",return_value=["501","502"]),
                  patch.object(tg,"call",side_effect=self.api),
                  patch.object(tg,"_biz_conn_id",return_value="biz"),
                  patch.object(brain.llm,"complete",return_value="Стоимость уточнит флорист."),
                  patch.object(app.threading,"Timer"),
                  patch.dict(tg._hooks,on_fare=lambda cq:fee.handle(cq,app._client_locks,app._send_text))):
            stack.enter_context(p)

    def api(self,method,**kw):
        self.events.append((method,kw))
        if self.failure and kw.get("business_connection_id"):
            return None
        self.i+=1
        return {"message_id":self.i}

    def start(self,town="Юца"):
        db.set_setting("delivq:"+self.c,town)
        self.assertTrue(fee.notify(self.c,town,"Клиент","Сколько стоит доставка?"))
        self.card()

    def card(self):
        self.q=json.loads(db.get_setting("fare:"+self.c))
        self.chat,self.mid=self.q["copies"][0]

    def click(self,action,user=501):
        tg._handle_callback({"from":{"id":user,"first_name":"Анна"},"id":"test",
            "message":{"chat":{"id":int(self.chat)},"message_id":self.mid},
            "data":"fare:"+self.q["id"]+":"+action},None)

    def replies(self):
        return [k for m,k in self.events if m=="sendMessage" and k.get("business_connection_id")]

    def amount(self):
        for a in ["open","shop1","1","5","0","0"]:
            self.click(a)

    def test_end_to_end(self):
        db.set_setting("delivery_town:"+self.c,"Юца")
        db.add_message(self.c,"user","Нужны розы сегодня, Юца")
        db.add_message(self.c,"assistant","Напишите номер фото")
        app.deliver(self.c,"Сколько стоит доставка на Юцу?")
        self.card()
        card=next(k for m,k in self.events if m=="sendMessage" and k["chat_id"]==self.staff)
        self.assertIn("Пятигорск",card["text"])
        self.assertIn("Юца",card["text"])
        self.assertIn("Орджоникидзе",card["text"])
        self.assertIn("Украинская",card["text"])
        self.assertNotIn("Открыть чат",str(card))
        self.events.clear()
        self.amount()
        self.assertFalse(self.replies())
        self.click("send1-1500")
        self.chat,self.mid=self.q["copies"][1]
        self.click("send1-1500",502)
        self.assertEqual(len(self.replies()),1)
        self.assertEqual(self.replies()[0]["chat_id"],self.c.split(":")[1])
        self.assertIn("1 500 ₽",self.replies()[0]["text"])
        self.assertFalse(db.get_setting("await:"+self.c))
        self.assertEqual(len([m for m,k in self.events if m=="editMessageText"]),2)

    def test_form5_fixed_keypad_and_empty_send(self):
        for key in ("await", "awaitmsgs", "fare", "delivq"):
            self.addCleanup(db.del_setting, f"{key}:{self.c}")
        self.start()
        self.addCleanup(db.del_setting, f"farepad:{self.chat}:{self.mid}")
        self.click("open")
        self.click("shop1")
        def panel():
            return next(k["reply_markup"]["inline_keyboard"]
                        for m,k in reversed(self.events) if m=="editMessageReplyMarkup")
        empty = panel()
        self.assertIn("Отправить клиенту", empty[-2][0]["text"])
        placeholder = empty[-2][0]["callback_data"].split(":")[-1]
        self.click(placeholder)
        self.assertFalse(self.replies())
        self.click("1")
        filled = panel()
        self.assertEqual([len(x) for x in empty], [len(x) for x in filled])
        self.assertEqual(empty[2:-2], filled[2:-2])
        self.click(placeholder)  # old empty button cannot send the new amount
        self.assertFalse(self.replies())
        self.click("back")
        self.assertEqual(panel(), empty)
        self.click("0")  # explicit zero continues to mean free delivery
        self.assertIn("Отправить клиенту · 0 ₽", panel()[-2][0]["text"])
        self.click("clear")
        self.assertEqual(panel(), empty)
        self.click(placeholder)
        self.assertFalse(self.replies())

    def test_address_one_shop_free(self):
        db.set_city(self.c,"Минеральные Воды")
        db.set_setting("draft:"+self.c,json.dumps({"адрес":"ул. Лесная, 12"}))
        self.start("Змейка")
        self.assertIn("Лесная, 12",self.q["route"])
        self.assertEqual(len(self.q["shops"]),1)
        for a in ("open","0","send0-0"):
            self.click(a)
        self.assertIn("бесплатная",self.replies()[0]["text"])

    def test_not_staff_stale_wrong_card(self):
        self.start()
        self.click("open",100)
        self.assertEqual(self.events[-1][1]["text"],"Нет доступа")
        self.amount()
        self.click("send0-1500")
        self.click("send1-150")
        self.click("send1-1500",502)
        mid=self.mid
        self.mid=12
        self.click("send1-1500")
        self.mid=mid
        db.set_setting("draft:"+self.c,json.dumps({"адрес":"ул. Другая, 10"}))
        self.click("send1-1500")
        brain.start_new_order(self.c)
        self.click("send1-1500")
        self.assertFalse(self.replies())

    def test_failure_then_retry(self):
        self.start()
        self.amount()
        self.failure=True
        self.click("send1-1500")
        self.assertTrue(db.get_setting("await:"+self.c))
        self.assertTrue(db.get_setting("delivq:"+self.c))
        self.assertFalse(any(m=="editMessageText" for m,k in self.events))
        self.failure=False
        self.click("send1-1500")
        self.assertFalse(db.get_setting("delivq:"+self.c))

    def test_two_clients(self):
        self.start()
        self.amount()
        orig=self.c
        self.c="tgb:other"
        db.set_city(self.c,"Пятигорск")
        self.start("Этока")
        for a in ("open","shop0","1","0","back","5","0","send0-150"):
            self.click(a)
        self.c=orig
        self.card()
        self.click("send1-1500")
        self.assertEqual([x["chat_id"] for x in self.replies()],["other",orig.split(":")[1]])

    def test_first_question(self):
        self.c="tgb:first_price"
        app.deliver(self.c,"Сколько стоит доставка на Юцу?")
        self.card()
        self.assertEqual(self.q["city"],"Пятигорск")
        self.assertIn("Юца",self.q["route"])
        self.assertIn("не указаны",self.q["route"])

    def test_clarify_first(self):
        self.c="tgb:clarify"
        app.deliver(self.c,"Сколько стоит доставка?")
        self.assertFalse(db.get_setting("fare:"+self.c))
        app.deliver(self.c,"Юца, ул. Садовая, 12")
        self.card()
        self.assertIn("Садовая",self.q["route"])

    def test_street_in_question(self):
        self.c="tgb:route_with_street"
        app.deliver(self.c,"Сколько стоит доставка на Юцу, ул. Садовая, 12?")
        self.card()
        self.assertEqual(self.q["route"],"Юца, ул. Садовая, 12")
        self.amount()
        self.click("send1-1500")
        quote=json.loads(db.get_setting("fare_quote:"+self.c))
        self.assertIn("Украинская",quote["shop"])
        self.assertEqual(quote["amount"],"1500")

    def test_cancel_and_correct(self):
        self.start()
        self.amount()
        self.click("close")
        self.click("send1-1500")
        self.assertFalse(self.replies())
        self.amount()
        self.click("clear")
        for a in ("9","0","0","send1-900"):
            self.click(a)
        self.assertIn("900 ₽",self.replies()[0]["text"])

    def test_other_question_not_closed(self):
        tg.notify_staff_wait(self.c,"Вопрос о наличии")
        self.start()
        self.amount()
        self.click("send1-1500")
        self.assertTrue(db.get_setting("await:"+self.c))
        self.assertIn("Вопрос о наличии",db.get_setting("awaitmsgs:"+self.c))

    def test_budget_with_delivery(self):
        from bot import catalog,images
        from test_flower_photos import bouquet
        cc=catalog.Catalog("mock")
        items=[bouquet(i,p) for i,p in enumerate([1100,1500,1700,2900])]
        cc.sections=[(catalog.SOURCES[1][0],items)]
        cc.by_code={x["code"]:x for x in items}
        with patch.dict(brain.catalog.by_city,{"Пятигорск":cc}),patch.object(images,"Image",None),patch.dict(
                tg._hooks,on_fare=lambda cq:fee.handle(cq,app._client_locks,app._send_text,app._resume_total_search)):
            app.deliver(self.c,"Букет до 3000 вместе с доставкой")
            self.assertIn("улицу и дом",self.replies()[-1]["text"])
            self.assertFalse(db.get_setting("fare:"+self.c))
            app.deliver(self.c,"ул. Кирова, 10")
            self.card()
            self.assertIn("Кирова",self.q["route"])
            self.assertFalse(any(m=="sendMediaGroup" for m,k in self.events))
            self.amount()
            self.click("send1-1500")
            self.assertIn("На цветы остаётся 1 500 ₽",self.replies()[-1]["text"])
            self.assertIn("1 100 ₽–1 500 ₽",self.replies()[-1]["text"])
            media=next(k["media"] for m,k in self.events if m=="sendMediaGroup")
            self.assertEqual({x["media"] for x in media},{"photo0","photo1"})

    def test_budget_known_address(self):
        r=brain.respond(self.c,"Нужны розы на 3000 рублей вместе с доставкой, ул. Кирова 20")
        self.assertIn("Кирова 20",r.delivery_dest)
        self.assertFalse(r.photos)
        app._resume_total_search(self.c,r.city,r.delivery_dest,3000)
        self.assertIn("весь бюджет",self.replies()[-1]["text"])

    def test_total_in_steps(self):
        c="tg:city_unknown_total"
        self.assertIn("город",brain.respond(c,"Букет до 3000 с доставкой").text)
        self.assertIn("улицу",brain.respond(c,"Птг").text)
        self.assertIn("Кирова",brain.respond(c,"Кирова 20").delivery_dest)

    def test_price_range(self):
        items=[{"price":150},{"price":250},{"price":190}]
        self.assertEqual(brain._selection_prices(items),"150 ₽–250 ₽")
        self.assertEqual(brain._selection_prices(items,10),"1 500 ₽–2 500 ₽")
        self.assertEqual(brain._selection_prices(items[:1]),"150 ₽")
