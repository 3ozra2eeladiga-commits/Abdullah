import unittest
from unittest.mock import patch
from bot import app, db


class SizeHint(unittest.TestCase):
    def setUp(self):
        self.c = 'tgb:hint_' + self._testMethodName
        for key in ('photo_batch', 'shown'):
            db.set_setting(key + ':' + self.c, 'x,y')
        app._last_incoming[self.c] = 1
        self.addCleanup(app._cancel_hint, self.c)
        self.send = self.enterContext(patch.object(app, '_send_text', return_value=True))
        self.save = self.enterContext(patch.object(db, 'add_message'))
        self.timer = self.enterContext(patch.object(app.threading, 'Timer'))

    def schedule(self):
        app._schedule_hint(self.c, 'x,y', 1)
        self.assertEqual(self.timer.call_args.args[0], 120)
        return self.timer.call_args.args[1]

    def test_once(self):
        fire = self.schedule()
        fire()
        fire()
        self.send.assert_called_once_with(self.c, app.ALBUM_NUDGE)
        self.assertNotIn('побольше', app.AVAIL_NOTE)

    def test_stop(self):
        for key in ('chosen', 'cardstep', 'photo_manual', 'photo_retry'):
            fire = self.schedule()
            db.set_setting(key + ':' + self.c, '1')
            fire()
            db.del_setting(key + ':' + self.c)
        fire = self.schedule()
        db.pause(self.c, 1)
        fire()
        self.send.assert_not_called()

    def test_changed(self):
        fire = self.schedule()
        db.set_setting('photo_batch:' + self.c, 'z')
        fire()
        self.send.assert_not_called()

    def test_reply(self):
        fire = self.schedule()
        app._last_incoming[self.c] = 2
        fire()
        self.send.assert_not_called()

    def test_restart(self):
        fire = self.schedule()
        with patch.dict(app._size_hints, clear=True):
            fire()
        self.send.assert_not_called()

    def test_error(self):
        self.send.side_effect = [False, TimeoutError()]
        self.schedule()()
        self.schedule()()
        self.save.assert_not_called()


class OrderDetails(unittest.TestCase):
    def test_address(self):
        self.assertEqual(app.brain.ADDRESS_Q, 'Подскажите, пожалуйста, на какой адрес доставить букет? 🚗')

    def test_budget(self):
        c = 'tg:synthetic_budget'
        for value in ('5000','5 000','5.000','5000р','5000 руб.','5к','5 к','5k','5 K','5т','5 т','5 тыс.','5тыс','5тысяч','5 тысяч'):
            self.assertEqual(app.brain._fix_budget_answer(c, value, 'Ваш бюджет?'), 'до 5000 ₽', value)
            self.assertEqual(app.brain._fix_budget_answer(c, value, 'Ваш адрес?'), value)

    def test_short_budget(self):
        for value, amount in [('пять тыщ',5000),('5 тыщщ',5000),('2,5к',2500),('3.5к',3500),('4 с половиной тысячи',4500)]:
            self.assertEqual(app.brain._fix_budget_answer('tg:budget', value, 'Бюджет?'), f'до {amount} ₽')

    def test_numbers(self):
        c = 'tg:prices'
        db.set_setting('album_all:'+c, 'a,b,c,d')
        items = [dict(code='c',price=2500), dict(code='d',price=3500)]
        result = app._album_prices(c, items, ['c','d'], 'Выберите')
        self.assertIn('3 — 2 500 ₽\n4 — 3 500 ₽', result)
        self.assertEqual(app._album_prices(c, items, ['c'], 'Ошибка'), 'Ошибка')

    def test_fare(self):
        import json
        city = 'Пятигорск'
        c = 'tg:fare-case'
        db.set_city(c, city)
        db.set_setting('fare_quote:'+c, json.dumps(dict(city=city,route=city+', Тестовая 1',amount='500',shop='test')))
        for addr, price in [('Тестовая 1','500'),('Тестовая 12','уточнят')]:
            order = {'город':city,'адрес':addr,'получение':'доставка','товары':[{'название':'Тест','цена_за_шт':2500,'кол-во':1,'сумма':2500}]}
            with patch.object(app.config,'DELIVERY_BY_FLORIST',True):
                app.brain._apply_client_state(order,c,city)
            self.assertEqual(order['доставка_цена'],price)
            if price=='500':
                self.assertIn('Итого: 3 000 ₽',app.brain._order_summary(order))
