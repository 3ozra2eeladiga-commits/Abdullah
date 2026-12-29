"""Дана · форма №2. Telegram transport, recognition and clock-sensitive shop status are local doubles."""
import unittest
from unittest.mock import patch
import test_flower_photos as base
from bot import photo_order as po, photo_flow as flow

app, db, tg, brain = base.app, base.db, base.tg, base.brain


class Bouquet(unittest.TestCase):
    def setUp(self):
        self.c = "tgb:" + self._testMethodName
        self.api, self.out = [], []
        if self._testMethodName.startswith("test_recheck_"):
            self.addCleanup(self.cleanup_recheck)
        for p in (patch.object(tg, "call", side_effect=self.call),
                  patch.object(tg, "staff_chats", return_value=["901"]),
                  patch.object(tg.config, "is_staff", side_effect=lambda u: u in (11, 12)),
                  patch.dict(tg._hooks, on_bouquet=app.on_bouquet),
                  patch.object(tg, "photo_bytes", return_value=b""),
                  patch.object(brain.llm, "classify_image", return_value="букет"),
                  patch.object(brain.llm, "complete", return_value=None),
                  patch.object(brain, "shops_closed_now", return_value=False),
                  patch.object(app, "_later"), patch.object(app, "_send_text", side_effect=self.send)):
            p.start()
            self.addCleanup(p.stop)

    def send(self, c, text):
        self.out.append((c, text))
        return True

    def call(self, method, **kw):
        self.api.append((method, kw))
        return {"message_id": len(self.api)}

    def start(self, text="Хочу такой", c=None, city=True, photo="image"):
        c = c or self.c
        if city:
            db.set_city(c, "Пятигорск")
        app.on_client_photo(c, photo, text)
        app._photos_settled(c)
        return po.current(c)

    def click(self, action, q=None, user=11, mid=None):
        q = q or po.current(self.c)
        tg._handle_callback({"id": "test", "from": {"id": user},
                             "message": {"chat": {"id": 901}, "message_id": mid or q["refs"][0][1]},
                             "data": f"bq:{action}:{q['id']}:{q['revision']}"}, None)

    def amount(self, value="3500", q=None, user=11):
        q = q or po.current(self.c)
        mid = int(q["prompt"].split(":")[-1])
        tg._handle({"chat": {"id": 901}, "from": {"id": user}, "text": value,
                    "reply_to_message": {"message_id": mid}}, self.fail)

    def turn(self, text):
        app.deliver(self.c, text)
        return self.out[-1][1]

    def test_request(self):
        q = self.start("Соберёте такой завтра в 15:00? До 5000 рублей, главное цвет и форму")
        self.assertEqual(q["limit"], 5000)
        self.assertTrue(q["wishes"])
        self.assertEqual(self.api[0][0], "sendPhoto")
        card = self.api[0][1]
        for word in ("Пятигорск", "завтра", "15:00", "5000", "форму", "Сможем собрать такой букет?"):
            self.assertIn(word, card["caption"])
        self.assertEqual([[b["text"] for b in row] for row in card["reply_markup"]["inline_keyboard"]],
                         [["✅ Можем повторить"], ["🌸 Можем собрать похожий"], ["🙋 Отвечу сам"]])
        self.assertEqual(self.out[0][1].count(po.SENT), 1)
        self.assertNotIn(po.BUDGET, self.out[0][1])

    def test_no_intent(self):
        self.assertFalse(self.start(""))
        self.assertFalse(self.api)
        self.assertIn("интересует", self.out[-1][1])
        self.assertIn(po.SENT, self.turn("Сколько стоит?"))
        self.assertNotIn(po.BUDGET, self.out[-1][1])

    def test_prior_intent(self):
        db.add_message(self.c, "user", "Можете повторить букет по фото?")
        self.assertTrue(self.start(""))

    def test_receipt(self):
        self.assertFalse(self.start("Вот чек об оплате"))
        self.assertFalse(self.api)

    def test_no_false_success(self):
        with patch.object(tg, "call", return_value=None):
            self.assertFalse(self.start())
        self.assertNotIn(po.SENT, self.out[-1][1])
        self.assertIn(po.SENT, self.turn("повторить"))

    def test_city(self):
        self.start(city=False)
        self.assertIn(brain.SHORT_CITY, self.out[-1][1])
        self.assertEqual(self.turn("3"), brain.OTHER_CITY_Q)
        self.assertIn(po.BUDGET, self.turn("Юца"))
        self.assertIn("Юца", flow.render(po.current(self.c)))
        self.assertEqual(db.get_city(self.c), "Пятигорск")

    def test_form8_delivery_question_during_photo_city_selection(self):
        self.addCleanup(po.invalidate, self.c)
        for key in ("await", "awaitmsgs", "fare", "delivq", "delivq_need"):
            self.addCleanup(db.del_setting, f"{key}:{self.c}")
        self.assertFalse(self.start("Сможете ли собрать?", city=False))
        self.assertIn(brain.SHORT_CITY, self.out[-1][1])
        question = "Сколько стоит доставка до Ессентуков?"
        answer = self.turn(question)
        q = po.current(self.c)
        self.assertEqual(q["photo"], "image")
        self.assertEqual(q["phase"], "waiting")
        self.assertEqual(db.get_setting("delivery_town:" + self.c), "Ессентуки")
        self.assertEqual(sum(m == "sendPhoto" for m, k in self.api), 1)
        import json
        fare = json.loads(db.get_setting("fare:" + self.c) or "{}")
        self.assertEqual(fare.get("dest"), "Ессентуки")
        self.assertTrue(any("Клиент спрашивает стоимость доставки" in k.get("text", "")
                            for m, k in self.api if m == "sendMessage"))
        self.assertIn("стоимость доставки", answer)
        self.assertIn(po.SENT, answer)
        self.assertEqual(flow.users(self.c).count(question), 1)
        self.assertFalse(db.last_order_id(self.c))
        self.assertIsNone(q["price"])
        self.assertFalse(q.get("budget"))
        self.assertIn("уточняет стоимость доставки", self.turn(question))
        self.assertEqual(json.loads(db.get_setting("fare:" + self.c))["id"], fare["id"])
        self.assertEqual(po.current(self.c)["id"], q["id"])
        self.assertEqual(sum(m == "sendPhoto" for m, k in self.api), 1)

    def test_form8_active_photo_separate_florist_price(self):
        import json
        from bot import delivery_quote as fee
        self.addCleanup(po.invalidate, self.c)
        for key in ("await", "awaitmsgs", "fare", "delivq", "fare_quote", "delivq_need"):
            self.addCleanup(db.del_setting, f"{key}:{self.c}")
        q = self.start("Хочу такой до 5000")
        self.click("same")
        self.amount("3500")
        self.turn("Сколько стоит доставка до Ессентуков?")
        fare = json.loads(db.get_setting("fare:" + self.c))
        self.assertEqual(fare["dest"], "Ессентуки")
        chat, mid = fare["copies"][0]
        send = lambda c, text: self.send(c, text)
        with patch.object(tg, "_biz_conn_id", return_value="test"), patch.dict(
                tg._hooks, on_fare=lambda cq: fee.handle(cq, app._client_locks, send)):
            for action in ("open", "shop0", "7", "0", "0", "send0-700"):
                tg._handle_callback({"id": "test", "from": {"id": 11},
                    "message": {"chat": {"id": int(chat)}, "message_id": mid},
                    "data": f"fare:{fare['id']}:{action}"}, None)
        self.assertIn("700 ₽", self.out[-1][1])
        original = po.current(self.c)
        self.assertEqual((original["id"], original["photo"], original["price"], original["limit"], original["phase"]),
                         (q["id"], q["photo"], 3500, 5000, "offered"))
        self.assertFalse(db.last_order_id(self.c))
        self.assertEqual(json.loads(db.get_setting("fare_quote:" + self.c))["amount"], "700")

    def test_form8_missing_destination_is_asked_then_forwarded(self):
        import json
        self.addCleanup(po.invalidate, self.c)
        for key in ("await", "awaitmsgs", "fare", "delivq", "delivq_need"):
            self.addCleanup(db.del_setting, f"{key}:{self.c}")
        q = self.start("Хочу такой")
        self.assertEqual(self.turn("Сколько стоит доставка?"), brain.DELIV_DEST_Q)
        self.assertFalse(db.get_setting("fare:" + self.c))
        self.turn("Ессентуки")
        self.assertEqual(json.loads(db.get_setting("fare:" + self.c))["dest"], "Ессентуки")
        self.assertEqual(po.current(self.c)["id"], q["id"])
        self.assertFalse(po.current(self.c).get("budget"))

    def test_form9_reject_catalogue_preserves_current_photo(self):
        self.addCleanup(po.invalidate, self.c)
        q = self.start("Сможете собрать такой?")
        self.assertTrue(q)
        for phrase in ("Нет, не из каталога, хочу по своему фото", "Не хочу из каталога"):
            with self.subTest(phrase=phrase):
                self.turn(phrase)
                current = po.current(self.c)
                self.assertIsNotNone(current)
                self.assertEqual((current["id"], current["photo"], current["phase"]),
                                 (q["id"], q["photo"], "waiting"))
                self.assertIsNone(current["price"])
                self.assertFalse(db.last_order_id(self.c))
        self.assertEqual(sum(m == "sendPhoto" for m, k in self.api), 1)

    def test_form9_catalogue_negation_does_not_accept_offer(self):
        self.addCleanup(po.invalidate, self.c)
        q = self.start("Сможете собрать такой?")
        self.click("same")
        self.amount("3500")
        self.turn("Да, но не из каталога")
        current = po.current(self.c)
        self.assertEqual((current["id"], current["price"], current["phase"]), (q["id"],3500,"offered"))
        self.assertFalse(db.last_order_id(self.c))
        self.turn("Не из каталога, покажите состав до сборки")
        self.assertTrue(po.current(self.c)["before"])
        self.assertFalse(po.current(self.c)["approved"])

    def test_form9_explicit_catalogue_switch_and_cancellation_remain(self):
        self.addCleanup(po.invalidate, self.c)
        self.start()
        self.assertFalse(flow.turn(po.current(self.c), "Покажите каталог", self.send))
        self.assertFalse(po.current(self.c))
        self.start()
        self.assertTrue(flow.turn(po.current(self.c), "Передумала", self.send))
        self.assertFalse(po.current(self.c))

    def test_budget(self):
        for text, cap in [("До 3000 рублей.", 3000), ("В пределах 5000.", 5000),
                          ("От 3000 до 4000.", 4000), ("Тысячи три.", 3000),
                          ("Желательно не дороже 6000.", 6000), ("Бюджет не ограничен.", None),
                          ("Пока не знаю.", None), ("Предложите варианты.", None),
                          ("Рассчитайте как на фото.", None)]:
            with self.subTest(text=text):
                label, n = po.budget(text)
                self.assertTrue(label)
                self.assertEqual(n, cap)

    def test_update(self):
        self.start()
        self.assertIn(po.BUDGET, self.out[-1][1])
        self.assertEqual(self.turn("Пока не знаю"), po.WISH)
        self.turn("Цвет и форму, завтра")
        self.assertEqual(sum(m == "sendPhoto" for m, k in self.api), 1)
        self.assertIn("Цвет и форму", self.api[-1][1]["caption"])
        self.assertEqual(sum(po.SENT in t for c,t in self.out), 1)

    def test_prices(self):
        for text in ("3500", "3 500", "3500 ₽", "3500 руб.", "3500 рублей"):
            self.assertEqual(po.price(text), 3500)
        for text in ("0", "", "-3500", "3000 или 4000", "3 50", "3000 4000", "1.5"):
            self.assertIsNone(po.price(text))

    def test_price_and_accept(self):
        self.start("Сколько стоит? На завтра")
        self.click("same")
        self.assertEqual(len(self.out), 1)
        self.amount("3 500 ₽")
        self.assertEqual(self.out[-1][1], "Да, можем собрать такой букет 🌸\nСтоимость — 3 500 ₽.\nОформим заказ?")
        self.assertIn(brain.WAY_Q, self.turn("Да"))
        self.assertFalse(db.last_order_id(self.c))
        o = brain._apply_client_state({"товары": [{"название":"другой букет", "сумма":8000}]}, self.c, "Пятигорск")
        self.assertEqual(o["сумма_товаров"], 3500)
        self.assertNotIn("Цену букета подтвердит", brain._order_summary(o))
        self.assertIn("3 500 ₽", flow.render(po.current(self.c)))

    def _form11_complete_before_offer(self):
        self.start("Сколько стоит? На завтра")
        self.click("same")
        self.amount()
        db.add_message(self.c, "user", "Самовывоз завтра в 15:00, Анна 80000000000, без открытки")
        db.set_setting("pickup_shop:" + self.c, brain._pickup_shops("Пятигорск")[0][0])
        db.set_setting("contacts:" + self.c, '{"me_name":"Анна","me_phone":"80000000000","pickup":true}')
        db.set_setting("nocard:" + self.c, "1")

    def test_form11_complete_offer_shows_summary_without_extra_yes(self):
        self._form11_complete_before_offer()
        total = self.turn("Да")
        self.assertIn("Всё верно?", total)
        self.assertIn("3 500 ₽", total)
        self.assertEqual(db.get_setting("summary_sent:" + self.c), total)
        self.assertFalse(db.last_order_id(self.c))
        with patch.object(tg, "notify_staff_order"), patch.object(tg, "ring"):
            self.turn("да")
        self.assertTrue(db.last_order_id(self.c))

    def test_form11_failed_delivery_does_not_confirm_unseen_summary(self):
        self._form11_complete_before_offer()
        with patch.object(app, "_send_text", return_value=False):
            app.deliver(self.c, "Да")
        self.assertFalse(db.get_setting("summary_sent:" + self.c))
        self.assertFalse(db.last_order_id(self.c))
        # A plain yes after the failed send still cannot create an order.
        self.turn("да")
        self.assertFalse(db.last_order_id(self.c))
        if not db.get_setting("summary_sent:" + self.c):
            self.assertIn("Всё верно?", self.turn("Повторить итог"))
        self.assertFalse(db.last_order_id(self.c))

    def test_form11_missing_details_are_not_skipped(self):
        self.start("Сколько стоит? На завтра")
        self.click("same")
        self.amount()
        self.assertIn(brain.WAY_Q, self.turn("Да"))
        self.assertFalse(db.get_setting("summary_sent:" + self.c))
        self.assertFalse(db.last_order_id(self.c))

    def test_correct(self):
        self.start("До 3000, повторить")
        self.click("similar")
        self.amount("нет")
        self.amount()
        self.assertEqual(len(self.out), 1)
        self.click("correct")
        self.amount("2900")
        self.assertIn("похожий букет", self.out[-1][1])
        self.assertIn("2 900 ₽", self.out[-1][1])

    def test_cancel_over(self):
        self.start("Хочу такой до 3000")
        self.click("same")
        old = po.current(self.c)
        self.click("cancel")
        self.amount(q=old)
        self.assertEqual(len(flow.buttons(po.current(self.c))), 3)
        self.click("similar")
        self.amount()
        self.assertEqual(len(self.out), 1)
        self.click("approve")
        self.assertEqual(len(self.out), 2)

    def test_revise(self):
        q = self.start()
        self.click("same")
        self.amount()
        self.assertEqual(self.turn("Дорого"), po.REVISE)
        self.turn("За 2500")
        r = po.current(self.c)
        self.assertEqual((q["id"], 3500, 2500), (r["id"], r["previous"], r["limit"]))
        self.click("similar")
        self.amount("2400")
        self.assertIn("2 400 ₽", self.out[-1][1])

    def test_form6_revision_alert_uses_existing_card_and_client_budget(self):
        old = self.start("Хочу такой до 5000 рублей")
        self.click("same")
        self.amount("4500")
        self.assertEqual(self.turn("Дорого"), po.REVISE)
        self.assertFalse(any("Новый бюджет клиента" in k.get("text", "") for m, k in self.api))
        self.turn("У меня бюджет до 3000 рублей")
        q = po.current(self.c)
        self.assertEqual((q["id"], q["photo"], q["previous"], q["limit"], q["price"]),
                         (old["id"], old["photo"], 4500, 3000, None))
        alerts = [k for m, k in self.api if m == "sendMessage" and
                  "Новый бюджет клиента" in k.get("text", "")]
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["reply_to_message_id"], q["refs"][0][1])
        self.assertIn("3000", alerts[0]["text"])
        self.assertIn("Отвечу сам", str(flow.buttons(q)))
        self.assertFalse(db.is_paused(self.c))
        self.click("take")
        self.assertTrue(db.is_paused(self.c))
        n = len(self.out)
        self.turn("А если розы?")
        self.assertEqual(len(self.out), n)
        self.click("update")
        self.amount("2800; розы")
        self.click("resume")
        self.assertFalse(db.is_paused(self.c))
        self.assertEqual(po.current(self.c)["price"], 2800)

    def test_form6_revision_delivery_objection_does_not_change_bouquet(self):
        self.start("Хочу такой до 5000 рублей")
        self.click("same")
        self.amount("4500")
        self.turn("Дорого за доставку, можно дешевле?")
        q = po.current(self.c)
        self.assertEqual((q["phase"], q["price"], q["limit"]), ("offered", 4500, 5000))
        self.assertNotEqual(self.out[-1][1], po.REVISE)

    def test_form6_revision_direct_budget_with_no_manual_pause(self):
        self.start()
        self.click("same")
        self.amount("4500")
        self.turn("Дорого, у меня бюджет 3000 рублей")
        q = po.current(self.c)
        self.assertEqual((q["phase"], q["limit"], q["previous"]), ("waiting", 3000, 4500))
        self.assertFalse(db.is_paused(self.c))
        self.click("similar")
        self.amount("2900")
        self.assertIn("2 900 ₽", self.out[-1][1])
        self.assertEqual(po.current(self.c)["phase"], "offered")

    def test_form6_third_distinct_revision_alert_without_limit(self):
        old = self.start("Хочу такой")
        self.click("same")
        self.amount("6000")
        for i, budget in enumerate((5000, 4000, 3000, 2500), 1):
            self.turn("Дорого")
            self.turn("Дорого")  # repeated while waiting for the new budget
            self.turn(f"Бюджет до {budget} рублей")
            self.turn(f"Бюджет до {budget} рублей")  # update while awaiting florist
            q = po.current(self.c)
            self.assertEqual(q["revisions"], i)
            self.assertEqual(q["id"], old["id"])
            self.assertFalse(db.is_paused(self.c))
            self.click("similar")
            self.amount(str(budget))
            self.assertEqual(po.current(self.c)["phase"], "offered")
        help_alerts = [k for m, k in self.api if m == "sendMessage" and
                       "Клиент несколько раз запросил пересчёт" in k.get("text", "")]
        self.assertEqual(len(help_alerts), 1)
        self.assertIn("3000", help_alerts[0]["text"])
        self.assertEqual(help_alerts[0]["reply_to_message_id"], old["refs"][0][1])
        self.assertIn("2 500 ₽", self.out[-1][1])

    def test_direct_revision(self):
        self.start()
        self.click("same")
        self.amount()
        self.assertNotIn(po.REVISE, self.turn("Я рассчитывала на 3000"))
        self.assertEqual(po.current(self.c)["limit"], 3000)

    def test_form7_resize_is_new_quote_for_same_bouquet(self):
        self.addCleanup(po.invalidate, self.c)
        for key in ("await", "awaitmsgs"):
            self.addCleanup(db.del_setting, f"{key}:{self.c}")
        q = self.start("Сколько стоит? На завтра")
        self.click("same")
        self.amount("2800")
        db.set_pending_order(self.c, {"товары": [{"название": "Букет по фото", "сумма": 2800}]})
        db.set_setting("summary_sent:" + self.c, "old summary")
        self.assertIn("флористу", self.turn("Давайте побольше его сделаем, где-то на 5к"))
        r = po.current(self.c)
        self.assertEqual(r["id"], q["id"])
        self.assertEqual(r["photo"], q["photo"])
        self.assertEqual(r["phase"], "waiting")
        self.assertEqual(r["previous"], 2800)
        self.assertIsNone(r["price"])
        self.assertIn("5к", r["budget"])
        self.assertIsNone(r["limit"])  # approximate budget, not an explicit ceiling
        self.assertTrue(any("побольше" in w for w in r["wishes"]))
        self.assertFalse(db.get_pending_order(self.c))
        self.assertFalse(db.get_setting("summary_sent:" + self.c))
        self.assertFalse(db.last_order_id(self.c))
        self.click("same")
        self.amount("4900")
        self.assertIn("4 900 ₽", self.out[-1][1])
        self.turn("Да")
        self.assertEqual(po.current(self.c)["price"], 4900)
        o = brain._apply_client_state({"товары": [
            {"код": "", "название": "Букет по фото", "сумма": 5000}
        ]}, self.c, "Пятигорск")
        self.assertEqual(len(o["товары"]), 1)
        self.assertEqual(o["сумма_товаров"], 4900)
        self.assertFalse(db.last_order_id(self.c))

    def test_form7_empty_addon_code_cannot_keep_second_bouquet(self):
        self.addCleanup(po.invalidate, self.c)
        for key in ("await", "awaitmsgs"):
            self.addCleanup(db.del_setting, f"{key}:{self.c}")
        self.start()
        self.click("same")
        self.amount("2800")
        self.turn("Да")
        o = {"товары": [
            {"код": "", "название": "Букет по фото", "сумма": 5000},
            {"код": "", "название": "Открытка", "сумма": 50},
        ]}
        for _ in range(2):
            brain._apply_client_state(o, self.c, "Пятигорск")
            self.assertEqual(len(o["товары"]), 2)
            self.assertEqual(o["сумма_товаров"], 2850)
            self.assertIn("2 850 ₽", brain._order_summary(o))
            self.assertNotIn("7 850", brain._order_summary(o))

    def test_form16_ambiguous_revision_only_clarifies(self):
        self.addCleanup(po.invalidate, self.c)
        for key in ("await", "awaitmsgs"):
            self.addCleanup(db.del_setting, f"{key}:{self.c}")
        self.start()
        self.click("same")
        self.amount("2800")
        self.assertEqual(self.turn("Хочу такой же, только побольше"), po.REVISE)
        before = po.current(self.c)
        calls = len(self.api)
        for ambiguous in ("5", "пятёрка", "5кк"):
            count = sum(m["role"] == "user" and m["content"] == ambiguous for m in db.history(self.c, 100))
            self.assertEqual(self.turn(ambiguous), brain.BUDGET_CLARIFY)
            self.assertEqual(sum(m["role"] == "user" and m["content"] == ambiguous for m in db.history(self.c, 100)), count+1)
            self.assertEqual(po.current(self.c), before)
            self.assertEqual(len(self.api), calls)
        self.assertIn("флористу", self.turn("На 5к."))
        current = po.current(self.c)
        self.assertEqual((current["id"], current["photo"], current["previous"], current["phase"]),
                         (before["id"], before["photo"], 2800, "waiting"))
        self.assertIn("5к", current["budget"])
        self.assertIsNone(current["limit"])  # target, not a hard cap

    def test_form7_resize_without_amount_then_budget(self):
        self.addCleanup(po.invalidate, self.c)
        for key in ("await", "awaitmsgs"):
            self.addCleanup(db.del_setting, f"{key}:{self.c}")
        self.start()
        self.click("same")
        self.amount("2800")
        self.assertEqual(self.turn("Хочу такой же, только побольше"), po.REVISE)
        self.assertEqual(po.current(self.c)["phase"], "revise")
        self.assertIn("флористу", self.turn("На 5к."))
        self.assertEqual(po.current(self.c)["phase"], "waiting")
        self.assertEqual(po.current(self.c)["previous"], 2800)

    def test_view(self):
        self.start()
        self.assertEqual(self.turn("Можно фото?"), po.OPTIONS)
        self.assertEqual(self.turn("1"), po.READY)
        self.assertEqual(self.turn("Покажите цветы до сборки"), po.BEFORE)
        self.assertFalse(db.is_paused(self.c))
        q = po.current(self.c)
        self.assertTrue(q["alerts"])
        self.assertEqual(db.get_city(self.c), "Пятигорск")
        o = brain._apply_client_state({}, self.c, "Пятигорск")
        card = app._format_order(db.save_order(self.c,o), self.c, brain.Reply(text="",order=o))
        self.assertIn(po.READY_MARK, card)
        self.assertIn(po.BLOCK, card)
        self.click("take")
        self.click("resume")
        self.assertIn(po.BLOCK, flow.render(po.current(self.c)))
        self.click("agreed")
        self.assertNotIn(po.BLOCK, flow.render(po.current(self.c)))

    def test_view_text(self):
        for line, kind in [("второй","before"),("2","before"),("готовый букет","ready"),
                           ("Цветы до сборки","before"),("первый","ready")]:
            self.assertEqual(flow.view_choice(line, True), kind)
        self.start()
        self.assertEqual(self.turn("Пришлите фото готового букета"), po.READY)
        self.assertIn("флориста", self.turn("Какие цветы будут вместо этих?"))

    def test_manual(self):
        self.start()
        self.click("take")
        self.assertTrue(db.is_paused(self.c))
        db.pause(self.c, -1)
        self.assertTrue(db.is_paused(self.c))
        app.deliver_debounced(self.c, "Доставка завтра")
        app._album_nudge(self.c, 123)
        app.on_client_photo(self.c, "extra", "замена")
        self.assertEqual(len(self.out), 1)
        self.assertTrue(self.start(c=self.c+"2"))
        self.click("update")
        self.amount("3200; розы")
        self.click("resume")
        q = po.current(self.c)
        self.assertFalse(db.is_paused(self.c))
        self.assertEqual((q["phase"],q["price"],q["composition"]), ("accepted",3200,"розы"))
        self.assertNotIn(brain.WAY_Q,self.out[-1][1])
        self.assertNotIn(brain.SHORT_CITY,self.out[-1][1])

    def test_concurrent(self):
        a = self.start()
        b = self.start(c=self.c+"2",photo="another")
        self.click("same", a, user=99)
        self.click("same", a, mid=b["refs"][0][1])
        self.assertFalse(po.current(self.c).get("prompt"))
        self.click("same", a)
        self.click("same", a)
        self.click("similar", b)
        qa, qb = po.current(self.c), po.current(self.c+"2")
        self.amount("4000",qb,user=12)
        self.assertEqual(len(self.out), 2)
        self.amount("4000",qb)
        self.amount("2500",qa)
        self.amount("2500",qa)
        self.assertEqual(len(self.out), 4)
        self.assertIn("4 000",self.out[2][1])
        self.assertEqual(self.out[2][0],self.c+"2")
        self.assertIn("2 500",self.out[3][1])
        self.assertEqual(self.out[3][0],self.c)

    def test_multi(self):
        app.on_client_photo(self.c,"a","Хочу такой в Пятигорске")
        app.on_client_photo(self.c,"b","")
        app._photos_settled(self.c)
        self.assertFalse(self.api)
        self.turn("2")
        self.assertEqual(po.current(self.c)["photo"],"b")
        self.click("same")
        old = po.current(self.c)
        self.turn("Передумала")
        n = len(self.out)
        self.amount(q=old)
        self.assertEqual(len(self.out), n)
        self.assertFalse(po.current(self.c))

    def test_checkout_with_approval(self):
        self.start("Сколько стоит? На завтра")
        self.click("same")
        self.amount()
        self.turn("Да")
        self.turn("Можно фото?")
        self.turn("2")
        self.turn("2")
        self.turn("1")
        self.assertIn("Открытку", self.turn("1 Анна\n2 80000000000\n3 15:00"))
        summary = self.turn("нет")
        self.assertFalse(db.last_order_id(self.c))
        self.assertNotIn("пришлю итог", summary)
        self.assertIn("3 500 ₽", summary)
        self.assertIn("Всё верно?", summary)
        self.assertIn("согласования", self.turn("да"))
        self.assertFalse(db.last_order_id(self.c))
        self.click("agreed")
        with patch.object(tg, "notify_staff_order"), patch.object(tg, "ring"):
            self.turn("да")
        self.assertTrue(db.last_order_id(self.c), self.out[-1])
        order = db.get_order(db.last_order_id(self.c))[1]
        self.assertEqual(order["сумма_товаров"], 3500)
        self.assertTrue(order["_photo_order"]["approved"])
        self.assertFalse(po.current(self.c))

    def cleanup_recheck(self):
        # The regression suite shares an in-memory database; leave other tests'
        # staff queues untouched, including synthetic orders and delivery requests.
        po.invalidate(self.c)
        for key, value in db.settings_like("%"):
            if key.endswith(":" + self.c) or (key.startswith(("oawait:", "ocheck:")) and value == self.c):
                db.del_setting(key)
        for row in db._exec("SELECT id FROM orders WHERE client=?", (self.c,)).fetchall():
            oid = row["id"]
            for key, _ in db.settings_like("%"):
                if key in {f"ostatus:{oid}", f"oawait:{oid}", f"cardshop:{oid}", f"dayno:{oid}",
                           f"dayof:{oid}", f"dayver:{oid}"} or key.startswith(f"orderref:{oid}:"):
                    db.del_setting(key)
        db._exec("DELETE FROM orders WHERE client=?", (self.c,))
        db._exec("DELETE FROM messages WHERE client=?", (self.c,))
        db._exec("DELETE FROM pauses WHERE client=?", (self.c,))

    def stale_turn(self, text, delay=7200):
        q = po.current(self.c)
        anchor = max(q.get("confirmed_at", 0), q.get("contact_at", 0), db.last_message_at(self.c))
        with patch.object(flow, "_now", return_value=anchor + delay):
            return self.turn(text)

    def test_recheck_at_two_hours_uses_original_card_and_offer(self):
        q = self.start("Хочу такой на завтра до 5000")
        self.click("same")
        self.amount()
        self.stale_turn("Да")
        active = po.current(self.c)
        self.assertTrue(active["recheck"])
        self.assertEqual((active["id"], active["photo"], active["price"], active["phase"]),
                         (q["id"], q["photo"], 3500, "accepted"))
        self.assertEqual(active["refs"], q["refs"])
        self.assertTrue(any(flow.RECHECK_NOTICE in t for c, t in self.out))
        self.assertEqual(sum(m == "sendPhoto" for m, k in self.api), 1)
        self.assertEqual(sum("Клиент вернулся после паузы" in k.get("text", "") for m, k in self.api), 1)
        self.turn("Доставка")
        self.assertEqual(sum("Клиент вернулся после паузы" in k.get("text", "") for m, k in self.api), 1)
        old = po.current(self.c)
        self.click("stock_ok", user=99)
        self.assertTrue(po.current(self.c)["recheck"])
        self.click("stock_ok")
        self.assertFalse(po.current(self.c).get("recheck"))
        self.assertEqual(po.current(self.c)["price"], 3500)
        self.assertEqual(po.current(self.c)["phase"], "accepted")
        n = len(self.out)
        self.click("stock_ok", q=old)
        self.assertEqual(len(self.out), n)
        self.assertFalse(db.last_order_id(self.c))

    def test_recheck_not_before_two_hours_or_on_courtesy(self):
        self.start("Хочу такой на завтра")
        self.click("same")
        self.amount()
        self.stale_turn("Да", 7199)
        self.assertFalse(po.current(self.c).get("recheck"))
        self.stale_turn("Спасибо")
        self.assertFalse(po.current(self.c).get("recheck"))
        self.assertFalse(any("Клиент вернулся после паузы" in k.get("text", "") for m, k in self.api))
        self.turn("Доставка")  # a polite return must not refresh an old quote
        self.assertTrue(po.current(self.c)["recheck"])

    def test_recheck_blocks_final_order_until_florist_checks_and_client_confirms(self):
        self.start("Сколько стоит? На завтра")
        self.click("same")
        self.amount()
        self.turn("Да")
        self.turn("2")
        self.turn("1")
        self.turn("1 Анна\n2 80000000000\n3 15:00")
        summary = self.turn("нет")
        self.assertFalse(db.last_order_id(self.c))
        self.assertNotIn("пришлю итог", summary)
        self.assertIn("Всё верно?", summary)
        before = db.get_pending_order(self.c)
        self.assertIn("3 500 ₽", summary)
        self.assertIn("повторной проверки", self.stale_turn("да"))
        self.assertFalse(db.last_order_id(self.c))
        self.assertEqual(db.get_pending_order(self.c), before)
        self.assertTrue(po.current(self.c).get("recheck_final"))
        for _ in range(3):
            self.assertIn("повторной проверки", self.turn("да"))
            self.assertFalse(db.last_order_id(self.c))
        self.assertFalse(db.is_paused(self.c))
        self.click("stock_ok")
        self.assertFalse(db.last_order_id(self.c))
        self.assertEqual(db.get_pending_order(self.c), before)
        self.assertIn("Подтвердите", self.out[-1][1])
        with patch.object(tg, "notify_staff_order"), patch.object(tg, "ring"):
            self.turn("да")
        order = db.get_order(db.last_order_id(self.c))[1]
        self.assertEqual(order["сумма_товаров"], 3500)
        self.assertEqual(order["получение"], "самовывоз")
        self.assertFalse(po.current(self.c))

    def test_recheck_fresh_quote_supersedes_and_old_action_cannot_release_it(self):
        self.start()
        self.click("same")
        self.amount()
        self.stale_turn("Да")
        old = po.current(self.c)
        self.turn("Дорого, можно до 2500 рублей?")
        self.assertFalse(po.current(self.c).get("recheck"))
        self.assertEqual(po.current(self.c)["phase"], "waiting")
        self.click("stock_ok", q=old)
        self.assertEqual(po.current(self.c)["phase"], "waiting")
        self.click("similar")
        self.amount("2500")
        self.assertEqual(po.current(self.c)["price"], 2500)
        self.assertFalse(po.current(self.c).get("recheck"))

    def test_recheck_alternative_is_manual_no_automatic_resume(self):
        self.start()
        self.click("same")
        self.amount()
        self.stale_turn("Да")
        self.click("take")
        self.assertTrue(db.is_paused(self.c))
        n = len(self.out)
        app.deliver(self.c, "Какие цветы остались?")
        self.assertEqual(len(self.out), n)
        self.click("resume")
        self.assertTrue(po.current(self.c)["recheck"])
        self.click("stock_ok")
        self.assertFalse(po.current(self.c).get("recheck"))

    def test_recheck_cancellation_and_no_paid_order_changes(self):
        self.start()
        self.click("same")
        self.amount()
        self.stale_turn("Передумала")
        self.assertFalse(po.current(self.c))
        self.assertFalse(any("Клиент вернулся после паузы" in k.get("text", "") for m, k in self.api))
        self.start()
        self.click("same")
        self.amount()
        # Simulate a previously accepted/paid active order. The freshness gate must not start.
        oid = db.save_order(self.c, {"сумма": 3500})
        db.set_setting("active_order:" + self.c, oid)
        db.set_setting(f"ostatus:{oid}", "paid")
        q = po.current(self.c)
        with patch.object(flow, "_now", return_value=q["confirmed_at"] + 7201):
            flow.observe_return(q, "Да", self.send)
        self.assertFalse(po.current(self.c).get("recheck"))
        self.assertEqual(db.get_setting(f"ostatus:{oid}"), "paid")

    def test_recheck_delivery_question_keeps_separate_fare_and_budget(self):
        self.start("Хочу такой до 5000")
        self.click("same")
        self.amount()
        self.stale_turn("Сколько стоит доставка до Ессентуков?")
        q = po.current(self.c)
        self.assertTrue(q["recheck"])
        self.assertEqual((q["price"], q["limit"], q["phase"]), (3500, 5000, "offered"))
        self.assertTrue(db.get_setting("fare:" + self.c))
        self.click("stock_ok")
        self.assertEqual(po.current(self.c)["price"], 3500)
        self.assertTrue(db.get_setting("fare:" + self.c))

    def test_recheck_legacy_offer_and_ambiguous_alert_delivery(self):
        self.start()
        self.click("same")
        self.amount()
        q = po.current(self.c)
        q.pop("confirmed_at", None)  # sessions created before this rule
        po.save(q)
        orig = tg.send
        attempts = []
        def flaky(chat, text, **kw):
            if "Клиент вернулся после паузы" in text:
                attempts.append(chat)
                raise TimeoutError("synthetic transport timeout")
            return orig(chat, text, **kw)
        with patch.object(tg, "send", side_effect=flaky):
            self.stale_turn("Да")
            self.turn("Доставка")
        self.assertEqual(len(attempts), 1)
        self.assertTrue(po.current(self.c)["recheck"])
        self.assertFalse(db.last_order_id(self.c))
        self.click("stock_ok")
        self.assertFalse(po.current(self.c).get("recheck"))

    def test_recheck_preserves_photo_choice_and_composition_approval(self):
        self.start("Хочу такой на завтра")
        self.click("same")
        self.amount()
        self.turn("Да")
        self.turn("Можно фото?")
        self.stale_turn("2")
        q = po.current(self.c)
        self.assertTrue(q["recheck"])
        self.assertTrue(q["before"])
        self.assertFalse(q["approved"])
        self.assertFalse(q.get("view"))
        self.click("stock_ok")
        self.assertFalse(po.current(self.c)["approved"])
        self.assertIn(po.BLOCK, flow.render(po.current(self.c)))
        self.click("agreed")
        self.assertTrue(po.current(self.c)["approved"])

    def test_budget_after_prompt(self):
        self.start()
        self.click("same")
        self.turn("Не дороже 2500")
        n = len(self.out)
        self.amount()
        self.assertEqual(len(self.out), n)
        self.assertEqual(po.current(self.c)["pending"], 3500)

    def test_new_photo_invalidates_old_price(self):
        self.start()
        self.click("same")
        old = po.current(self.c)
        self.start("Рассчитайте такой", photo="new")
        n = len(self.out)
        self.amount(q=old)
        self.assertEqual(len(self.out), n)
        self.assertEqual(po.current(self.c)["photo"], "new")

    def test_photo_while_awaiting_way(self):
        self.start("На завтра хочу такой до 5000, главное цвет")
        self.assertIn(brain.WAY_Q, self.out[-1][1])
        self.assertEqual(self.turn("Можно фото?"), po.OPTIONS)
        self.click("same")
        self.amount()
        self.assertEqual(self.turn("1"), po.READY)
        self.assertIn(brain.WAY_Q, self.turn("да"))
        self.assertEqual(db.get_city(self.c), "Пятигорск")

    def test_questions_about_flowers(self):
        self.start()
        self.assertIn("флориста", self.turn("Перечислите замены"))
        self.assertFalse(po.current(self.c).get("before"))

    def test_timeout_not_repeated(self):
        self.start()
        self.click("same")
        q = po.current(self.c)
        with patch.object(app, "_send_text", side_effect=TimeoutError) as send:
            self.amount(q=q)
            self.amount(q=q)
            send.assert_called_once()
        self.assertEqual(po.current(self.c)["phase"], "sending")

    def test_manual_over_limit(self):
        self.start("Хочу такой до 3000")
        self.click("take")
        self.click("update")
        self.amount("3200; розы")
        q = po.current(self.c)
        self.assertIn("Подтвердить сумму", str(flow.buttons(q)))
        self.assertIn("Выше бюджета", flow.render(q))
        self.click("approve")
        self.assertEqual(po.current(self.c)["price"], 3200)
        self.assertEqual(len(self.out), 1)
        self.click("resume")
        self.assertFalse(db.is_paused(self.c))
