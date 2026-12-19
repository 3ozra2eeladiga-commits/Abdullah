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
