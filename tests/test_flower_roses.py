"""Ответ города, ассортимент роз и реальные переходы через app.deliver с имитацией Telegram."""
import unittest
from unittest.mock import patch
import test_flower_photos as base

brain, db, catalog = base.brain, base.db, base.catalog


class Roses(unittest.TestCase):
    def test_recipient_phone_and_address_together(self):
        import json
        db.set_city(self.c, self.city)
        self.deliver("Нужны розы на завтра")
        for item in self.pools[0]:
            item["stock"] = 120
        self.deliver("3, 101 шт")
        self.deliver("Давайте на ваш вкус")
        code = db.get_setting("chosen:"+self.c)
        db.add_message(self.c, "user", "Доставка завтра")
        db.set_setting("contacts:"+self.c, json.dumps({"me_name":"Анна","me_phone":"80000000001"}))
        db.set_setting("surprise:"+self.c, "2")
        db.add_message(self.c, "assistant", "Напишите имя получателя и где её найти")
        text = self.deliver("Её номер телефона 80000000002 адрес сами узнайте")[-1][1]["text"]
        self.assertIn("Адрес уточним", text)
        self.assertNotIn("номер фото", text)
        self.assertNotIn("Адрес доставки", text)
        self.assertIn("интервал", text.lower())
        self.assertEqual(db.get_setting("chosen:"+self.c),code)
        self.assertEqual(db.get_setting("roseqty:"+self.c),"101")
        self.assertEqual(brain._contacts(self.c)["to_phone"], "80000000002")
        self.assertEqual(brain._contacts(self.c)["me_phone"], "80000000001")
        self.assertFalse(db.get_setting("surprise:"+self.c))
        self.assertFalse(db.last_order_id(self.c))

    def test_delegated_pack(self):
        self.start()
        self.deliver("1")
        self.deliver("3, 15 шт")
        for phrase in ("Что посоветуете?", "А пышная сколько?", "Какая лучше?", "Пышная?"):
            self.assertIn(brain.PACK_Q, self.deliver(phrase)[0][1]["text"])
            self.assertFalse(db.get_setting("pack:"+self.c))
        out = self.deliver("Давайте на ваш вкус")[0][1]["text"]
        self.assertIn("без доплаты", out)
        self.assertEqual(db.get_setting("pack:"+self.c), "free")
        self.assertIn(brain.WAY_Q, out)

    def test_discount_does_not_replace_customer(self):
        self.start()
        self.deliver("1")
        for item in self.pools[0]:
            item["stock"] = 120
        self.deliver("3, 101 шт")
        self.deliver("на ваше усмотрение")
        db.add_message(self.c,"assistant","Как вас зовут?")
        db.set_setting("lastq:"+self.c, "Как вас зовут?")
        self.deliver("Анна")
        self.assertEqual(brain._contacts(self.c).get("me_name"), "Анна")
        for message in ("Скажите пожалуйста скидку сделаете", "Скидочка будет?", "А уступите"):
            out = self.deliver(message)[-1][1]["text"]
            self.assertIn("флорист",out)
            self.assertIn("телефон",out)
            self.assertEqual(brain._contacts(self.c).get("me_name"), "Анна")
            self.assertFalse(brain._name_from(message))

    api = base.Photos.api
    deliver = base.Photos.deliver

    def setUp(self):
        base.Photos.setUp(self)
        self.c = "tgb:roses_" + self._testMethodName
        hours = patch.object(brain, "_closed_now_note", return_value="")
        hours.start()
        self.addCleanup(hours.stop)
        self.pools = []
        for n, city in enumerate(brain.catalog.city_names):
            cc = catalog.Catalog("mock")
            roses = [dict(base.bouquet(100+n*100+i, 99+15*(i//2)),
                          title=f"Роза {city} {i}", stock=60) for i in range(26)]
            invalid = [dict(base.bouquet(500, 300), title="Роза", stock=0),
                       dict(base.bouquet(501, 300), title="Роза", images=[]),
                       dict(base.bouquet(502, 300), title="Тюльпан розовый")]
            mixed = [dict(self.items[-10], title="15 роз", price=4999)]
            cc.sections = [(catalog.SOURCES[1][0],mixed),(catalog.SOURCES[5][0],roses+invalid)]
            cc.by_code = {x["code"]:x for x in roses+mixed+invalid}
            brain.catalog.by_city[city] = cc
            self.pools.append(roses)

    def start(self):
        msg = self.deliver("Здравствуйте! Мне нужны розы на сейчас")
        self.assertIn("какой город",msg[0][1]["text"])
        for key in ("album_all", "shown", "photo_retry", "photo_batch"):
            db.set_setting(f"{key}:{self.c}",self.old)
        self.assertFalse(brain._picked_by_digit(self.c,"1",self.city))

    def test_screenshot(self):
        self.start()
        events = self.deliver("1")
        self.assertEqual([x[0] for x in events],["sendMediaGroup","sendMessage"])
        self.assertIn(self.city,events[-1][1]["text"])
        self.assertEqual(db.get_city(self.c),self.city)
        self.assertFalse(db.get_setting("chosen:"+self.c))
        self.assertTrue(db.get_setting("asap:"+self.c))
        codes = db.get_setting("album_all:"+self.c).split(",")
        self.assertEqual(len(codes),10)
        self.assertTrue(set(codes) <= {x["code"] for x in self.pools[0]})
        prices = [brain.catalog.get(c,self.city)["price"] for c in codes]
        self.assertEqual(len(set(prices)),10)
        self.assertNotIn(prices,[sorted(prices), sorted(prices,reverse=True)])
        self.assertIn("Сколько штук",self.deliver("1")[0][1]["text"])
        self.assertEqual(db.get_setting("chosen:"+self.c),codes[0])
        self.assertIn(brain.PACK_Q,self.deliver("15")[0][1]["text"])
        self.assertIn("Доставка или самовывоз",self.deliver("простая")[0][1]["text"])
        self.assertEqual(db.get_setting("pack:"+self.c),"free")
        self.assertEqual(db.get_setting("roseqty:"+self.c),"15")

    def test_second_city(self):
        self.start()
        events=self.deliver("2")
        self.assertTrue(all("Минеральные Воды" in p["caption"] for p in events[0][1]["media"]))
        self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_failed_album_repeat_digit(self):
        self.start()
        self.call.side_effect=lambda method,**kw: self.api(method,**kw) if method=="sendMessage" else None
        self.assertIn("Не удалось",self.deliver("1")[-1][1]["text"])
        for key in ("album_all","shown","chosen"):
            self.assertFalse(db.get_setting(f"{key}:{self.c}"))
        pending=db.get_setting("photo_retry:"+self.c)
        self.call.side_effect=self.api
        self.assertEqual(self.deliver("1")[0][0],"sendMediaGroup")
        self.assertEqual(db.get_setting("album_all:"+self.c),pending)
        self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_more_and_retry(self):
        db.set_city(self.c,self.city)
        self.deliver("Какие розы есть на завтра?")
        first=db.get_setting("photo_batch:"+self.c)
        self.deliver("Ещё")
        second=db.get_setting("photo_batch:"+self.c)
        self.assertFalse(set(first.split(",")) & set(second.split(",")))
        self.deliver("Фото не пришло")
        self.assertEqual(second,db.get_setting("photo_batch:"+self.c))

    def test_other_city(self):
        self.start()
        self.assertIn("посёлок",self.deliver("3")[0][1]["text"])
        self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_unknown_city_question(self):
        self.assertIn("какой город",self.deliver("Какие есть розы?")[0][1]["text"])
        event = self.deliver("1")[0]
        self.assertEqual(event[0], "sendMessage")
        self.assertIn(brain.DATE_ONLY_Q, event[1]["text"])
        self.assertFalse(db.get_setting("album_all:" + self.c))
        self.assertEqual(self.deliver("На завтра")[0][0], "sendMediaGroup")

    def test_no_roses(self):
        self.start()
        self.pools[0][:] = []
        brain.catalog.get_city(self.city).sections.pop()
        events=self.deliver("1")
        self.assertEqual(len(events),1)
        self.assertIn("флориста",events[0][1]["text"])
        self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_quantity_and_amount(self):
        db.set_city(self.c,self.city)
        self.deliver("15 роз на завтра до 3000 рублей")
        self.assertEqual(db.get_setting("roseqty:"+self.c),"15")
        for code in db.get_setting("album_all:"+self.c).split(","):
            self.assertLessEqual(brain.catalog.get(code,self.city)["price"]*15,3000)

    def test_explicit_bouquet(self):
        self.assertFalse(brain._rose_request("Букет из 15 роз"))
        self.assertFalse(brain._rose_request("Не нужны розы"))
        self.assertFalse(brain._rose_request("розовые тюльпаны"))

    def test_existing_city_and_old_way_question(self):
        self.start()
        db.set_city(self.c,brain.catalog.city_names[1])
        db.set_setting("lastq:"+self.c,brain.WAY_Q)
        self.deliver("1")
        self.assertEqual(db.get_city(self.c),self.city)
        self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_photo_and_count(self):
        self.start()
        self.deliver("1")
        codes=db.get_setting("album_all:"+self.c).split(",")
        self.assertIn(brain.PACK_Q,self.deliver("3, 15 шт")[0][1]["text"])
        self.assertIn("Доставка или самовывоз",self.deliver("пышная")[0][1]["text"])
        self.assertEqual(db.get_setting("chosen:"+self.c),codes[2])
        self.assertEqual(db.get_setting("roseqty:"+self.c),"15")

    def test_quantity_matching_a_different_price(self):
        for phrase in ("101 шт", "101"):
            with self.subTest(phrase=phrase):
                self.c = "tgb:price_count_" + str(len(phrase))
                self.start()
                for i, item in enumerate(self.pools[0]):
                    item.update(price=110 + i, stock=120)
                self.deliver("1")
                codes = db.get_setting("album_all:" + self.c).split(",")
                other = brain.catalog.get(codes[0], self.city)
                other["price"] = 101
                self.deliver("Фото 2")
                text = self.deliver(phrase)[0][1]["text"]
                self.assertEqual(db.get_setting("chosen:" + self.c), codes[1])
                self.assertEqual(db.get_setting("roseqty:" + self.c), "101")
                self.assertIn(brain.PACK_Q, text)

    def test_photo_number_can_equal_quantity(self):
        for city_index, number, phrase in ((1, 7, "фото 7, 7 шт"), (2, 3, "3, 3 шт")):
            with self.subTest(phrase=phrase):
                self.c = f"tgb:equal_photo_{city_index}"
                self.start()
                self.deliver(str(city_index))
                code = db.get_setting("album_all:"+self.c).split(",")[number - 1]
                text = self.deliver(phrase)[0][1]["text"]
                self.assertEqual(db.get_setting("chosen:"+self.c), code)
                self.assertEqual(db.get_setting("roseqty:"+self.c), str(number))
                self.assertIn(brain.PACK_Q, text)
                self.assertNotIn("Сколько штук", text)

    def test_pack_before_delivery_form(self):
        db.set_city(self.c, self.city)
        self.deliver("Нужны розы сегодня с доставкой")
        code = db.get_setting("album_all:"+self.c).split(",")[0]
        brain.catalog.get(code,self.city)["price"] = 350
        text = self.deliver("1 - 21шт")[0][1]["text"]
        self.assertIn("21 шт", text)
        self.assertIn(brain._pack_options(7350), text)
        self.assertIn("7 950 ₽", text)
        self.assertNotIn("ФИО", text)
        self.assertNotIn("Ваше имя", text)
        self.assertNotIn(brain.WAY_Q, text)
        for question in ("Сколько стоит пышная?", "Да"):
            self.assertIn(brain.PACK_Q, self.deliver(question)[0][1]["text"])
            self.assertFalse(db.get_setting("pack:"+self.c))
        form = self.deliver("пышная")[0][1]["text"]
        self.assertIn("Ваша фамилия и имя", form)
        self.assertNotIn("ФИО", form)
        self.assertEqual(db.get_setting("pack:"+self.c), "lush")
        order = {"город": self.city, "товары": []}
        for _ in range(2):
            brain._apply_client_state(order, self.c, self.city)
            self.assertEqual([i["сумма"] for i in order["товары"]], [7350, 600])

    def test_budget_followup(self):
        self.start()
        self.deliver("1")
        self.assertTrue(all("Роза Пятигорск" in p["caption"]
                            for p in self.deliver("А на 2000 рублей?")[0][1]["media"]))

    def test_yutsa_catalog_and_destination(self):
        self.deliver("Добрый вечер! Мне нужны розы побыстрее")
        events=self.deliver("Юца")
        self.assertEqual(db.get_city(self.c),"Пятигорск")
        self.assertTrue(all("Пятигорск" not in k["text"] for m,k in events if m=="sendMessage"))
        self.assertIn("Юца",events[-1][1]["text"])
        self.assertEqual(events[0][0],"sendMediaGroup")
        self.assertIn("Юца",self.deliver("Ещё")[-1][1]["text"])
        self.assertEqual(brain._deliv_dest(self.c,self.city,"Сколько стоит доставка на Юцу?",[]),"Юца")
        brain.start_new_order(self.c)
        self.assertEqual(brain._client_town(self.c,self.city),self.city)

    def test_nearby_names(self):
        for phrase in ("Юца","на Юцу","в Юце","из Юцы"):
            self.assertEqual(brain.catalog.match_city(phrase),self.city)
        self.assertEqual(brain.catalog.match_city("Змейка"),"Минеральные Воды")
        self.assertEqual(brain.catalog.match_city("в Ессентуки"),self.city)

    def test_followup_new_photos(self):
        for i,t in enumerate(("Фото пришлете?", "Фото пришлёте?", "А где розы?", "Скиньте фотографии", "Будут фото?", "Покажи разницу")):
            self.c = f"tgb:followup{i}"
            self.deliver("Добрый вечер! Мне нужны розы побыстрее")
            first = self.deliver("1")[0][1]["media"]
            again = self.deliver(t)[0][1]["media"]
            self.assertTrue(all("Роза Пятигорск" in p["caption"] for p in again))
            self.assertFalse({x["media"] for x in first} & {x["media"] for x in again})

    def test_video(self):
        for i,it in enumerate(self.pools[0]):
            it["title"] = f"Роза PINK {i}" if i<22 else f"Роза RED {i}"
        self.start()
        seen=set()
        for t in ("1","Это всё?", "Розовые"):
            events=self.deliver(t)
            self.assertEqual([x[0] for x in events],["sendMediaGroup","sendMessage"])
            photos=events[0][1]["media"]
            self.assertFalse(seen & {p["media"] for p in photos})
            seen.update(p["media"] for p in photos)
        self.assertTrue(all("PINK" in p["caption"] for p in photos))
        self.assertIn("Розовые", events[-1][1]["text"])
        next_events=self.deliver("Будут фото?")
        if next_events[0][0]=="sendPhoto":
            self.assertIn("PINK",next_events[0][1]["caption"])
            next_events=self.deliver("Ещё")
        self.assertIn("Новых сортов",next_events[0][1]["text"])
        self.assertFalse(db.get_setting("chosen:"+self.c))

    def test_color_before_city(self):
        for i,it in enumerate(self.pools[0]):
            it["title"] = f"Роза PINK {i}" if i<20 else f"Роза RED {i}"
        self.deliver("Нужны 15 розовых роз до 4000 рублей")
        self.assertIn(brain.DATE_ONLY_Q,self.deliver("1")[0][1]["text"])
        events=self.deliver("На завтра")
        self.assertTrue(all("PINK" in p["caption"] for p in events[0][1]["media"]))
        self.assertEqual(db.get_setting("rose_colors:"+self.c),"розовые")
        self.deliver("А белые?")
        self.assertEqual(db.get_setting("rose_limit:"+self.c),"4000")
        self.assertEqual(db.get_setting("roseqty:"+self.c),"15")
        brain.start_new_order(self.c)
        self.assertFalse(db.get_setting("rose_colors:"+self.c))

    def test_duplicate_varieties(self):
        a,b,c,d,e=self.pools[0][:5]
        for it,title in zip((a,b,c,d,e),("EXPLORER 70см (Эквадор)","Эксплорер 60-70см (Местная)",
                                         "EXPLORER 80-90см (Эквадор)","Pink Ohara","Pink Xpression")):
            it["title"]="Роза "+title
        e["images"]=[d["images"][0]+"?v=1"]
        self.assertEqual(len(brain._distinct_roses([a,b,c,d,e],[],10)),2)
        self.assertFalse(brain._distinct_roses([b,c,e],[a,d],10))

    def test_ai_promise(self):
        self.start()
        self.deliver("1")
        with patch.object(brain,"respond",return_value=brain.Reply(text="Покажу разницу.",city=self.city)):
            self.assertEqual(self.deliver("А в чём отличие?")[0][0],"sendMediaGroup")

    def test_auto_retry_only_missing(self):
        self.start()
        groups=[]
        def partial(method,**kw):
            if method=="sendMediaGroup":
                groups.append(kw["media"])
                if len(groups)==1:
                    return [{"message_id":1},{"message_id":2}]
            return self.api(method,**kw)
        self.call.side_effect=partial
        events=self.deliver("1")
        self.assertEqual(len(groups),2)
        self.assertEqual(groups[0][2:],groups[1])
        self.assertEqual(len(db.get_setting("album_all:"+self.c).split(",")),10)
        self.assertFalse(db.get_setting("photo_retry:"+self.c))
        self.assertNotIn("повторить",events[-1][1]["text"])

    def test_retry_without_prompt(self):
        self.start()
        attempt=[]
        def fail(method,**kw):
            if method=="sendMediaGroup":
                attempt.append(kw["media"])
                if len(attempt)==1:
                    return None
            if method=="sendPhoto":
                return None
            return self.api(method,**kw)
        self.call.side_effect=fail
        self.deliver("1")
        self.assertEqual(attempt[0],attempt[1])
        self.assertEqual(len(db.get_setting("album_all:"+self.c).split(",")),10)

    def test_only_prepared_photos(self):
        self.start()
        pool=self.pools[0][:12]
        with patch.object(base.images,"cached_rose",side_effect=lambda it: it["code"].encode() if it in pool else None):
            self.deliver("1")
        self.assertTrue(set(db.get_setting("photo_batch:"+self.c).split(",")) <= {x["code"] for x in pool})

    def test_cache_survives_restart(self):
        import tempfile
        from bot import config,images
        with tempfile.TemporaryDirectory() as folder, patch.object(config,"DB_PATH",folder+"/test.db"), \
                patch.object(images,"Image",True),patch.dict(images._rose_photos,{},clear=True), \
                patch.object(images,"jpeg_bytes",return_value=b"\xff\xd8image\xff\xd9") as get:
            it=self.pools[0][0]
            images.warm_roses([it])
            images._rose_photos.clear()
            images.warm_roses([it])
            self.assertTrue(images.cached_rose(it))
            get.assert_called_once()
            self.assertIsNone(images.cached_rose(dict(it,images=["changed"])))

class MariaRequests(unittest.TestCase):
    api = base.Photos.api
    deliver = base.Photos.deliver
    setUp = Roses.setUp
    start = Roses.start

    def test_short_selected(self):
        self.start()
        self.deliver("1")
        text = self.deliver("3, 75 шт")[0][1]["text"]
        self.assertIn("другой сорт", text)
        self.assertIn("флорист", text.lower())
        self.assertNotIn("Отлично", text)

    def test_short_catalog(self):
        db.set_city(self.c, self.city)
        r = brain.respond(self.c, "Нужно 101 розу на сегодня")
        self.assertIn("другой сорт", r.text)
        self.assertIn("101", r.text)

    def test_florist_note(self):
        for note, flag in [("Розы не заменять", True), ("Без замены пионов", True),
                           ("Розы можно заменить", False), ("Не заменять открытку", False)]:
            o = {"комментарий":note}
            oid = db.save_order(self.c,o)
            card = base.app._format_order(oid,self.c,brain.Reply(text="",order=o))
            self.assertEqual("⚠️ Не заменять" in card, flag)
            self.assertIn(note,card)

    def test_sample(self):
        base.app._save_photo_buf(self.c,{"photos":["mock"]})
        with patch.object(base.app,"_send_text") as send:
            base.app._photo_nudge(self.c)
            self.assertIn("что вас интересует на фотографии",send.call_args.args[1])
            base.app._photo_nudge(self.c)
            send.assert_called_once()

    def test_voice_review(self):
        tg=base.tg
        msg={"business_message":{"chat":{"id":777001},"from":{"id":777001},"voice":{"duration":2}}}
        with patch.object(tg,"biz_allowed",return_value=True), patch.object(tg.config,"biz_ignored",return_value=False), \
                patch.object(tg,"_recognize_voice") as voice, patch.object(tg,"send_client") as send:
            from unittest.mock import Mock
            deliver=Mock()
            text="Доставка на улицу Весенняя, дом 15 с 20 до 22, телефон 89000000000"
            voice.return_value=(text,"")
            tg._handle_business(msg,deliver)
            deliver.assert_called_once_with("tgb:777001",text,quote="")
            summary=send.call_args.args[1]
            self.assertIn("Весенняя",summary)
            self.assertIn("20:00",summary)
            self.assertIn("22:00",summary)
            self.assertNotIn("89000000000",summary)
            self.assertNotIn("\n",summary)
            send.reset_mock()
            voice.return_value=("Нужно 15 роз к 12:00","")
            tg._handle_business(msg,deliver)
            send.assert_not_called()
            db.pause("tgb:777001",1)
            voice.return_value=(text,"")
            tg._handle_business(msg,deliver)
            send.assert_not_called()

    def test_sample_active_flow(self):
        db.set_city(self.c,self.city)
        with patch.object(base.app, "_avail_request", return_value=77), \
                patch.object(base.tg,"photo_bytes",return_value=b""), \
                patch.object(brain.llm,"classify_image",return_value="букет") as kind, \
                patch.object(base.app,"_send_text") as send:
            for caption, expected in [("Хочу такой до 3500 рублей",True),("Важнее состав",False),("Открытка",False)]:
                kind.return_value = "открытка" if caption=="Открытка" else "букет"
                base.app._photo_question(self.c,{"photos":["mock"],"texts":[caption]})
                self.assertEqual("цветовую гамму, форму или состав" in send.call_args.args[1],expected)

    def test_pickup_contact(self):
        order={"получение":"самовывоз","заказчик":"Тест","товары":[]}
        self.assertEqual(brain._contacts_next_q({"pickup":True,"me_name":"Тест","me_phone":"00000000000"}),"")
        oid=db.save_order(self.c, order)
        for card in [brain._order_summary(order),base.app._format_order(oid,self.c,brain.Reply(text="",order=order))]:
            self.assertIn("Заказчик",card)
            self.assertNotIn("Получатель",card)
