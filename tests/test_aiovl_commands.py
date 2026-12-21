"""Command conveniences keep first-match routing and Dispatcher commit boundaries."""
import asyncio
import json
import unittest

from aiovl import Bot, CommandObject, Dispatcher, Router


def update(text, number="1"):
    return {"version": 1, "updateId": number, "botId": "bot_example_01",
            "chat": {"kind": "private", "id": "chat_example"}, "text": text}


class CommandTests(unittest.TestCase):
    def test_legacy_handler_still_receives_only_original_update(self):
        router, seen = Router(), []
        @router.on_command("/start", "/help")
        def handler(item):
            seen.append(item)
        item = update("/help words")
        self.assertTrue(asyncio.run(router.dispatch(item)))
        self.assertEqual(seen, [item])
        self.assertEqual(set(item), {"version", "updateId", "botId", "chat", "text"})

    def test_argument_object_preserves_matched_alias_case_and_argument_tail(self):
        router, seen = Router(), []
        @router.on_command("/start", "/help", with_args=True, ignore_case=True)
        async def handler(item, command):
            seen.append(command)
        asyncio.run(router.dispatch(update("  /HELP\t first  second\nthird  ")))
        self.assertEqual(seen, [CommandObject("HELP", "first  second\nthird  ")])
        self.assertEqual(seen[0].prefix, "/")

    def test_missing_arguments_are_none_and_registration_is_case_sensitive_by_default(self):
        router, seen = Router(), []
        @router.on_command("/start", with_args=True)
        def handler(item, *, command):
            seen.append(command.args)
        self.assertFalse(asyncio.run(router.dispatch(update("/START"))))
        self.assertTrue(asyncio.run(router.dispatch(update("/start \t  "))))
        self.assertEqual(seen, [None])

    def test_generic_handler_and_overlapping_aliases_retain_registration_priority(self):
        router, seen = Router(), []
        @router.on_text()
        def first(item): seen.append("generic")
        @router.on_command("/start", "/help", with_args=True)
        def later(item, command): seen.append("command")
        asyncio.run(router.dispatch(update("/help")))
        self.assertEqual(seen, ["generic"])
        router, seen = Router(), []
        @router.on_command("/one", "/shared")
        def one(item): seen.append("one")
        @router.on_command("/two", "/shared")
        def two(item): seen.append("two")
        asyncio.run(router.dispatch(update("/shared")))
        self.assertEqual(seen, ["one"])

    def test_prefixes_and_bot_mentions_are_not_silently_stripped(self):
        router = Router()
        @router.on_command("/help")
        def handler(item): self.fail("Unsupported token matched")
        for text in ("help", "!help", "/help@other_bot", "/helpful", "   "):
            self.assertFalse(asyncio.run(router.dispatch(update(text))))

    def test_callback_registration_never_receives_plain_text_with_same_value(self):
        router, seen = Router(), []
        @router.on_callback("/help")
        def callback(item): self.fail("Callback received text")
        @router.on_command("/help")
        def command(item): seen.append("command")
        asyncio.run(router.dispatch(update("/help")))
        self.assertEqual(seen, ["command"])

    def test_invalid_alias_and_option_types_fail_at_registration(self):
        for value in (None, [], "start", "/", "/has space", "/has\nline"):
            with self.assertRaises(ValueError):
                Router().on_command("/ok", value)
        for kwargs in ({"ignore_case": 1}, {"with_args": "yes"}):
            with self.assertRaises(ValueError):
                Router().on_command("/ok", **kwargs)

    def test_command_object_repr_hides_arguments(self):
        self.assertNotIn("private", repr(CommandObject("synthetic-private-command", "private arguments")))

    def test_handler_error_does_not_advance_or_ack_and_is_not_retried(self):
        router, calls, handled = Router(), [], []
        @router.on_command("/go", "/alias", with_args=True)
        async def handler(item, command):
            handled.append(command.args)
            raise RuntimeError("synthetic handler failure")
        async def transport(method, path, headers, body, timeout):
            calls.append(path)
            return {"ok": True, "result": [update("/alias payload")]}
        async def run():
            dispatcher = Dispatcher(Bot("synthetic-token-0123456789", transport=transport,
                                        base_url="https://example.invalid"), "bot_example_01", router,
                                    acknowledge=True, retry_transport=True)
            with self.assertRaisesRegex(RuntimeError, "synthetic handler failure"):
                await dispatcher.poll_once()
            self.assertIsNone(dispatcher.offset)
        asyncio.run(run())
        self.assertEqual(handled, ["payload"])
        self.assertEqual(calls, ["/v1/cloud-bots/getUpdates"])

    def test_alias_success_is_acknowledged_after_handler_completion(self):
        router, order = Router(), []
        @router.on_command("/go", "/alias", with_args=True)
        def handler(item, command): order.append(("handler", command.args))
        async def transport(method, path, headers, body, timeout):
            if path.endswith("getUpdates"):
                return {"ok": True, "result": [update("/alias payload")]}
            order.append(("ack", json.loads(body)["through"]))
            return {"ok": True, "result": {"acknowledgedThrough": "1"}}
        async def run():
            dispatcher = Dispatcher(Bot("synthetic-token-0123456789", transport=transport,
                                        base_url="https://example.invalid"), "bot_example_01", router,
                                    acknowledge=True)
            self.assertEqual(await dispatcher.poll_once(), 1)
            self.assertEqual(dispatcher.offset, "1")
        asyncio.run(run())
        self.assertEqual(order, [("handler", "payload"), ("ack", "1")])
