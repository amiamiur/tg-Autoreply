import unittest
from pathlib import Path

from bot.api import Telegram, make_llm
from bot.main import handle_update
from bot.responder import Responder, load_rules, match_rule
from bot.storage import Storage

SETTINGS = load_rules(str(Path(__file__).parent.parent / "rules.json"))


class FakeTelegram:
    def __init__(self):
        self.sent = []

    def send(self, chat_id, text, business_id=None):
        self.sent.append((chat_id, text, business_id))


def update(text, sender=1, business=False, **extra):
    message = {"chat": {"id": 1, "type": "private"}, "from": {"id": sender}, "text": text, **extra}
    if business:
        message["business_connection_id"] = "bc1"
    return {"business_message" if business else "message": message}


class RulesTest(unittest.TestCase):
    def test_keyword_any_case(self):
        self.assertIn("Стоимость", match_rule("ЦЕНЫ какие?", SETTINGS["rules"]))

    def test_keyword_inside_word_ignored(self):
        self.assertIsNone(match_rule("Нужна оценка", SETTINGS["rules"]))


class ResponderTest(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.storage = Storage()

    def llm(self, messages):
        self.calls.append(messages)
        return "Ответ ИИ"

    def test_rule_has_priority_over_llm(self):
        Responder(SETTINGS, self.storage, self.llm).reply(1, "Какой график?")
        self.assertEqual(self.calls, [])

    def test_llm_gets_history(self):
        responder = Responder(SETTINGS, self.storage, self.llm)
        responder.reply(1, "Меня зовут Анна")
        self.assertEqual(responder.reply(1, "Как меня зовут?"), "Ответ ИИ")
        self.assertIn("Меня зовут Анна", [m["content"] for m in self.calls[1]])

    def test_history_separate_between_chats(self):
        responder = Responder(SETTINGS, self.storage, self.llm)
        responder.reply(1, "секрет")
        responder.reply(2, "вопрос")
        self.assertNotIn("секрет", [m["content"] for m in self.calls[1]])

    def test_fallback_without_llm(self):
        self.assertEqual(Responder(SETTINGS, self.storage).reply(1, "абв"), SETTINGS["fallback"])

    def test_fallback_on_llm_error(self):
        def broken(messages):
            raise TimeoutError
        with self.assertLogs("bot.responder", "WARNING"):
            answer = Responder(SETTINGS, self.storage, broken).reply(1, "абв")
        self.assertEqual(answer, SETTINGS["fallback"])


class HandlerTest(unittest.TestCase):
    def setUp(self):
        self.telegram = FakeTelegram()
        self.responder = Responder(SETTINGS, Storage())

    def handle(self, data):
        handle_update(data, self.telegram, self.responder, 600)

    def test_start_and_reset(self):
        self.handle(update("привет"))
        self.handle(update("/reset"))
        self.assertEqual(self.responder.storage.history(1), [])
        self.handle(update("/start"))
        self.assertIn("автоответчик", self.telegram.sent[-1][1])

    def test_business_reply(self):
        self.handle(update("привет", business=True))
        self.assertEqual(self.telegram.sent[0][2], "bc1")

    def test_owner_reply_pauses_bot(self):
        self.handle(update("Я сам отвечу", sender=99, business=True))
        self.handle(update("привет", business=True))
        self.assertEqual(self.telegram.sent, [])

    def test_own_bot_message_ignored(self):
        self.handle(update("текст", sender=99, business=True, sender_business_bot={"id": 5}))
        self.assertFalse(self.responder.storage.is_paused(1))

    def test_non_text(self):
        self.handle(update(None))
        self.assertIn("только текстовые", self.telegram.sent[0][1])

    def test_group_ignored(self):
        data = update("привет")
        data["message"]["chat"]["type"] = "group"
        self.handle(data)
        self.assertEqual(self.telegram.sent, [])


class StorageAndApiTest(unittest.TestCase):
    def test_pause_expires(self):
        storage = Storage()
        storage.pause(1, 60, now=1000)
        self.assertTrue(storage.is_paused(1, now=1059))
        self.assertFalse(storage.is_paused(1, now=1061))

    def test_send_payload(self):
        calls = []
        Telegram("T", post=lambda *a: calls.append(a)).send(7, "x" * 5000, "bc1")
        url, payload = calls[0]
        self.assertTrue(url.endswith("/botT/sendMessage"))
        self.assertEqual(len(payload["text"]), 4096)
        self.assertEqual(payload["business_connection_id"], "bc1")

    def test_llm_request_and_response(self):
        def post(url, payload, headers):
            self.assertEqual(headers["Authorization"], "Bearer K")
            return {"choices": [{"message": {"content": "ок"}}]}
        self.assertEqual(make_llm("u", "K", "m", post)([]), "ок")


if __name__ == "__main__":
    unittest.main()
