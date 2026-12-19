import unittest
from unittest.mock import patch
import test_flower_photos as base

b, db, catalog = base.brain,base.db,base.catalog
P,M="Пятигорск","Минеральные Воды"

class City(unittest.TestCase):
    def setUp(self):
        self.c="tg:maria_city_"+self._testMethodName
        for obj,key,val in [(b,"_closed_now_note",""),(b.llm,"complete",None)]:
            p=patch.object(obj,key,return_value=val)
            mock=p.start()
            if key=="complete":
                mock.side_effect=AssertionError("unexpected AI")
            self.addCleanup(p.stop)

    def test_short(self):
        self.assertEqual(b.respond(self.c,"Здравствуйте!").text,"Здравствуйте! 🌸 В каком городе нужны цветы?")
        self.assertIn(P,b.respond(self.c,"1").text)
        self.assertEqual(db.get_city(self.c),P)

    def test_ptg(self):
        b.respond(self.c,"Привет")
        self.assertIn(P,b.respond(self.c,"Птг").text)
        self.assertIsNone(b.catalog.match_city("оптгде"))

    def test_mv(self):
        b.respond(self.c,"Добрый день")
        self.assertIn("Минеральные Воды?",b.respond(self.c,"МВ").text)
        self.assertFalse(db.get_city(self.c))
        self.assertIn(M,b.respond(self.c,"Да").text)
        self.assertEqual(db.get_city(self.c),M)

    def test_mv_no(self):
        b.respond(self.c,"мв")
        self.assertEqual(b.respond(self.c,"Нет").text,b.SHORT_CITY)
        self.assertIn(P,b.respond(self.c,"1").text)

    def test_pickup(self):
        for town,city in (("Юце",P),("Змейке",M)):
            text=b.respond(self.c+town,"Есть самовывоз в "+town+"?").text
            self.assertIn(city,text)
            self.assertIn(b._city_shops(city)[0][0],text)

    def test_pickup_followup(self):
        b.respond(self.c,"Юца")
        self.assertIn(P,b.respond(self.c,"А самовывоз есть?").text)

    def test_price(self):
        db.set_city(self.c,P)
        db.set_setting("chosen:"+self.c,"000001")
        db.set_setting("fare_quote:"+self.c,"{}")
        a,c=catalog.Catalog("a"),catalog.Catalog("b")
        a.by_code={"000001":base.bouquet(1,1500)}
        c.by_code={"000001":base.bouquet(1,1800)}
        with patch.dict(b.catalog.by_city,{P:a,M:c}):
            ans=b.respond(self.c,"Поменяйте город на Минеральные Воды")
            self.assertIn("1 500 ₽",ans.text)
            self.assertIn("1 800 ₽",ans.text)
            self.assertEqual(db.get_city(self.c),M)
            self.assertFalse(db.get_setting("fare_quote:"+self.c))
            c.by_code["000001"]["price"]=1500
            self.assertFalse(b._city_price_notice(self.c,M,P))
            a.by_code={}
            self.assertFalse(b._city_price_notice(self.c,M,P))

    def test_rose_count(self):
        item=dict(base.bouquet(1,200),title="Роза Explorer",stock=70)
        cc=catalog.Catalog("mock")
        cc.sections=[(catalog.SOURCES[5][0],[item])]
        cc.by_code={item["code"]:item}
        with patch.dict(b.catalog.by_city,{P:cc}):
            b.respond(self.c,"51 роза")
            r=b.respond(self.c,"Птг")
            self.assertIn(P,r.text)
            self.assertEqual(len(r.photos),1)
            caption=base.tg._album_caption(r.photos[0],1)
            self.assertIn("200 ₽ за 1 шт.",caption)
            self.assertIn("51 шт. — 10 200 ₽ без упаковки",caption)
            self.assertNotIn("rose_count",item)
            self.assertNotIn("без упаковки",base.tg._album_caption(item,1))

    def test_stem_filter(self):
        for phrase in ("60см","60 см","60 сантиметров","длина 60"):
            self.assertEqual(b._stem_request(phrase),(60,60))
        self.assertEqual(b._stem_request("50–70 см"),(50,70))
        self.assertIsNone(b._stem_request("51 роза до 2000 рублей"))
        self.assertTrue(b._stem_matches("Роза Snowflake 60-70 (Эквадор)",(65,65)))
        self.assertFalse(b._stem_matches("Роза Pink 40см",(60,60)))

    def test_stem_menu(self):
        cc=catalog.Catalog("mock")
        roses=[dict(base.bouquet(i,150),title=f"Роза Explorer {size}см",stock=70)
               for i,size in enumerate(["40","50-60","80-90"])]
        cc.sections=[(catalog.SOURCES[5][0],roses)]
        cc.by_code={x["code"]:x for x in roses}
        with patch.dict(b.catalog.by_city,{P:cc}):
            b.respond(self.c,"51 роза 60 см до 9000 рублей")
            r=b.respond(self.c,"1")
            self.assertEqual([it["code"] for it in r.photos],["000001"])
            self.assertIn("точную длину",r.text)
            db.set_setting("album_all:"+self.c,"000001")
            r=b.respond(self.c,"А 80 см?")
            self.assertEqual([it["code"] for it in r.photos],["000002"])
            self.assertEqual(r.photos[0]["rose_count"],51)
            self.assertEqual(db.get_setting("rose_limit:"+self.c),"9000")
            self.assertFalse(b.respond(self.c,"120 см").photos)
            self.assertIn("№ 1",b.respond(self.c,"Любой длины").text)
            self.assertFalse(db.get_setting("rose_length:"+self.c))
            b.start_new_order(self.c)
            self.assertFalse(db.get_setting("rose_length:"+self.c))

    def test_except_red(self):
        cc=catalog.Catalog("mock")
        roses=[dict(base.bouquet(i,150),title=f"Роза {name} 60см",stock=70)
               for i,name in enumerate(["Explorer","Pink Ohara","Madame Red","Белая","неизвестная"])]
        cc.sections=[(catalog.SOURCES[5][0],roses)]
        cc.by_code={x["code"]:x for x in roses}
        with patch.dict(b.catalog.by_city,{P:cc}):
            db.set_city(self.c,P)
            db.set_setting("roses:"+self.c,"роза")
            for msg in ("Любого цвета, кроме красных","60 см","Ещё"):
                r=b.respond(self.c,msg)
                self.assertEqual({it["code"] for it in r.photos},{"000001","000003"})
            self.assertEqual(len(b.respond(self.c,"Тогда красные").photos),2)

    def test_pink_shades(self):
        for phrase,wanted,excluded in (("Нежно-розовые","Mandala","Pink Floyd"),("ярко розовых","Pink Floyd","Pink Ohara")):
            colors=b._rose_colors(phrase)
            self.assertEqual(len(colors),1)
            self.assertTrue(b._rose_matches({"title":wanted},colors))
            self.assertFalse(b._rose_matches({"title":excluded},colors))
            self.assertFalse(b._rose_matches({"title":"Pink Unknown"},colors))
            self.assertTrue(b._rose_matches({"title":excluded},["розовые"]))

    def test_lengths_one_photo(self):
        cc=catalog.Catalog("mock")
        roses=[dict(base.bouquet(i,150+50*i),title=f"Роза Explorer {size}см",stock=70 if i<2 else 0)
               for i,size in enumerate(["40","60","80"])]
        cc.sections=[(catalog.SOURCES[5][0],roses)]
        cc.by_code={x["code"]:x for x in roses}
        db.set_city(self.c,P)
        db.set_setting("roses:"+self.c,"роза")
        db.set_setting("album_all:"+self.c,"000000")
        with patch.dict(b.catalog.by_city,{P:cc}),patch.object(base.images,"Image",None),patch.object(base.tg,"call",return_value={"message_id":888}) as api:
            r=b.respond(self.c,"Какие есть длины?")
            self.assertEqual(len(r.photos),1)
            base.app._send_album(self.c,r.photos)
            caption=api.call_args.kwargs["caption"]
            self.assertIn("2А · 40см — 150 ₽",caption)
            self.assertIn("2Б · 60см — 200 ₽",caption)
            self.assertNotIn("80см",caption)
            self.assertIn("букву",b.respond(self.c,"2").text)
            self.assertFalse(db.get_setting("chosen:"+self.c))
            self.assertIn("60см",b.respond(self.c,"2б").text)
            self.assertEqual(db.get_setting("chosen:"+self.c),"000001")
            self.assertIn("3 000 ₽",b.respond(self.c,"15").text)

    def test_sizes_changed(self):
        import json
        cc=catalog.Catalog("mock")
        cc.by_code={"000001":base.bouquet(1,350)}
        db.set_setting("roses:"+self.c,"роза")
        db.set_setting("rose_options:"+self.c,json.dumps({"11":[["000001",300]]}))
        with patch.dict(b.catalog.by_city,{P:cc}):
            self.assertIn("изменились",b._size_choice(self.c,P,"11А"))
            b.start_new_order(self.c)
            self.assertIsNone(b._size_choice(self.c,P,"11А"))

    def test_buds(self):
        with patch.object(b,"_respond",return_value=b.Reply(text="Принято")):
            b.respond(self.c,"Только закрытые бутоны")
            self.assertTrue(db.get_setting("closed_buds:"+self.c))
            b.respond(self.c,"Можно и раскрытые")
            self.assertFalse(db.get_setting("closed_buds:"+self.c))
            b.respond(self.c,"Хочу закрытые бутоны")
            b.start_new_order(self.c)
            self.assertFalse(db.get_setting("closed_buds:"+self.c))
            b.respond(self.c,"Текст открытки — только закрытые бутоны")
            self.assertFalse(db.get_setting("closed_buds:"+self.c))
        order={"_closed_buds":True,"товары":[],"город":P}
        oid=db.save_order(self.c,order)
        self.assertIn("только закрытые бутоны",base.app._format_order(oid,self.c,b.Reply(order=order)))

    def test_delivery_details(self):
        db.set_city(self.c,P)
        db.set_setting("chosen:"+self.c,"000002")
        db.add_message(self.c,"user","Доставка завтра")
        db.add_message(self.c,"assistant","Напишите адрес доставки")
        r=b.respond(self.c,"ул. Кирова 10")
        self.assertIn("Адрес доставки — ул. Кирова 10",r.text)
        self.assertNotIn("Адрес",r.text.split("\n",1)[1])
        b.respond(self.c,"Позвоните перед выездом")
        self.assertTrue(db.get_setting("call_before:"+self.c))
        r=b.respond(self.c,"Анна 89000000001, Мария 89000000002")
        self.assertIn("Кто получит",r.text)
        self.assertNotIn("89000000001",r.text)
        b.respond(self.c,"1")
        self.assertEqual(b._contacts(self.c)["to_phone"],"89000000001")
        self.assertEqual(b._contacts(self.c)["me_phone"],"89000000002")
        self.assertEqual(db.get_setting("chosen:"+self.c),"000002")
        self.assertIn("…1234",b.respond(self.c,"89001234").text)
        self.assertIn("Использовать",b.respond(self.c,"Получаю сама").text)
        b.respond(self.c,"Да")
        self.assertEqual(b._contacts(self.c)["to_phone"],"89000000002")
