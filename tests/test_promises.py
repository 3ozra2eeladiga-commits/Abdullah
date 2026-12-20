"""Questions to florists. No network, AI, customer data or real orders."""
import json
import os
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
from bot import app, brain, config, db, telegram_bot as tg


class Promises(unittest.TestCase):
    def setUp(self):
        self.client = "tgb:" + self._testMethodName
        db.set_city(self.client, "Пятигорск")
        self.addCleanup(db.clear_history, self.client)
        self.sent, self.staff, self.marks = [], [], []
        self.failure = None
        self.seq = 0
        for p in (patch.object(config, "is_staff", return_value=True),
                  patch.object(tg, "ensure_staff_keyboard"),
                  patch.object(tg, "staff_chats", return_value=["101", "102"]),
                  patch.object(tg, "call", side_effect=self.api),
                  patch.object(tg, "_biz_conn_id", return_value="test"),
                  patch.object(brain, "respond"),
                  patch.dict(tg._hooks, on_question=app.on_question)):
            self.enterContext(p)

    def api(self, method, **kw):
        if method.startswith("editMessage"):
            self.marks.append(kw)
        if method == "sendMessage":
            if kw.get("business_connection_id"):
                if self.failure == "exception":
                    raise TimeoutError
                if self.failure == "client":
                    return None
                self.sent.append(kw["text"])
            elif self.failure == "staff":
                return None
            else:
                self.staff.append(kw["text"])
        self.seq += 1
        return {"message_id": self.seq}

    def ask(self, question="Можно заменить ленту?", handoff=False):
        brain.respond.return_value = brain.Reply(text="Передала флористу", question=question, handoff=handoff)
        app.deliver(self.client, "Проверка")
        return db.get_setting("q_seq")

    def click(self, qid, mid, action="yes", chat=101):
        tg._handle_callback({"from": {"id": chat}, "id": "test", "data": f"q:{action}:{qid}",
                             "message": {"chat": {"id": chat}, "message_id": mid}}, None)

    def write(self, mid):
        brain.respond.return_value = brain.Reply(text="Лента в наличии.")
        tg._handle({"from": {"id": 101}, "chat": {"id": 101}, "reply_to_message": {"message_id": mid},
                    "text": "Лента есть"}, app.deliver_debounced)

    def test_staff_unavailable(self):
        self.failure = "staff"
        for q, handoff in (("Есть пионы?", False), ("", True), ("Поиск сорта", False)):
            self.ask(q, handoff)
            self.assertEqual(self.sent[-1], app._RETRY_STAFF)
            self.assertFalse(db.get_setting("await:" + self.client))
            self.assertFalse(db.is_paused(self.client))

    def test_retry_and_duplicates(self):
        q = self.ask()
        self.sent.clear()
        for self.failure in ("client", "exception"):
            self.click(q, 1)
            self.assertFalse(db.get_setting("q_done:" + q))
            self.assertTrue(db.get_setting("await:" + self.client))
            self.assertFalse(self.marks)
        self.failure = None
        self.click(q, 1)
        self.click(q, 2, "no", 102)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(db.get_setting("q_done:" + q), "yes")
        self.assertFalse(db.get_setting("await:" + self.client))

    def test_two_questions_and_unrelated_delivery(self):
        first = self.ask()
        second = self.ask("А можно добавить зелень?")
        tg.notify_staff_wait(self.client, "Другой вопрос")
        db.set_setting("delivq:" + self.client, "Юца")
        self.click(first, 1)
        waiting = json.loads(db.get_setting("awaitmsgs:" + self.client))
        self.assertEqual(len(waiting), 4)
        self.assertTrue(db.get_setting("await:" + self.client))
        self.assertEqual(db.get_setting("delivq:" + self.client), "Юца")
        self.assertFalse(db.get_setting("q_done:" + second))

    def test_stale_button(self):
        q = self.ask()
        self.sent.clear()
        self.click(q, 50)
        self.assertFalse(self.sent)
        db.add_message(self.client, "user", "Другой букет")
        brain.start_new_order(self.client)
        self.click(q, 1)
        self.assertFalse(self.sent)

    def test_free_text_only_closes_its_own_question_on_success(self):
        first = self.ask()
        self.ask("Найдутся белые пионы?")
        self.sent.clear()
        self.failure = "client"
        self.write(1)
        self.assertFalse(db.get_setting("q_done:" + first))
        self.assertNotIn("Передал клиенту", self.staff[-1])
        self.assertTrue(db.get_setting("await:" + self.client))
        self.failure = None
        self.write(1)
        self.click(first, 2, "no", 102)
        self.assertEqual(self.sent, ["Лента в наличии."])
        self.assertEqual(len(json.loads(db.get_setting("awaitmsgs:" + self.client))), 2)

    def test_other_keeps_pending_until_actual_response(self):
        q = self.ask()
        self.click(q, 1, "other")
        self.assertTrue(db.get_setting("await:" + self.client))
        self.assertFalse(db.get_setting("q_done:" + q))
        self.write(1)
        self.assertFalse(db.get_setting("await:" + self.client))
        self.assertEqual(self.sent[-1], "Лента в наличии.")

    def test_staff_queue_preserves_question_and_separates_chats(self):
        q = self.ask()
        self.sent.clear()
        self.click(q, 1, chat=102)  # другая копия в другом чате, тот же номер сообщения
        self.assertFalse(self.sent)
        opened = app._open_wait(101, (0, self.client, 1, "request", 0, "Замена"))
        mid = opened["message_id"]
        self.assertEqual(db.get_setting(f"qref:101:{mid}"), q)
        tg._handle_callback({"from": {"id": 101}, "id": "test", "data": "write:x:0",
                             "message": {"chat": {"id": 101}, "message_id": mid}}, None)
        self.write(self.seq)
        self.assertEqual(self.sent, ["Лента в наличии."])
        self.assertEqual(db.get_setting("q_done:" + q), "text")
        self.assertFalse(db.get_setting("await:" + self.client))

    def test_handoff_includes_question_once(self):
        self.ask("Расскажите о замене сорта", handoff=True)
        self.assertTrue(db.is_paused(self.client))
        self.assertEqual(len(self.staff), 2)
        for text in self.staff:
            self.assertEqual(text.count("Расскажите о замене сорта"), 1)
