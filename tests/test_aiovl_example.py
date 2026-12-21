"""Import and exercise the runnable example with an in-memory bot only."""
import asyncio
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

import aiovl


class ExampleTests(unittest.TestCase):
    def test_example_routes_alias_arguments_keyboards_and_unknown_callbacks_offline(self):
        class FakeBot:
            def __init__(self):
                self.sent, self.answered = [], []
            async def send_message(self, chat, text, **kwargs):
                self.sent.append((chat, text, kwargs))
            async def answer_callback_query(self, query_id, **kwargs):
                self.answered.append((query_id, kwargs))
        path = Path(__file__).resolve().parents[1] / "examples" / "echo.py"
        with patch.dict("sys.modules", {"aiovl": aiovl}):
            module = runpy.run_path(str(path), run_name="offline_aiovl_example")
        bot = FakeBot()
        router = module["make_router"](bot)
        chat = {"kind": "private", "id": "chat_example"}
        async def run():
            for number, text in enumerate(("/help", "/say two words", "/keyboard", "ordinary"), 1):
                await router.dispatch({"chat": chat, "text": text, "updateId": str(number)})
            for number, data in enumerate(("hello", "old-button"), 5):
                await router.dispatch({"chat": chat, "updateId": str(number), "callbackQuery": {
                    "id": "callback_" + str(number) * 32, "data": data, "messageId": "1"}})
        asyncio.run(run())
        self.assertEqual(bot.sent[0][2]["reply_markup"]["type"], "inline")
        self.assertEqual(bot.sent[1][1], "two words")
        self.assertEqual(bot.sent[2][2]["reply_markup"]["type"], "reply")
        self.assertEqual(bot.sent[3][1], "ordinary")
        self.assertEqual(len(bot.answered), 2)
        self.assertEqual(len({item[2]["request_id"] for item in bot.sent}), len(bot.sent))
