"""Offline VLook keyboard boundary and mutation regressions; no live transport."""
import asyncio
import copy
import json
import unittest

from aiovl import Bot, CloudBotValidationError, InlineKeyboardBuilder, ReplyKeyboardBuilder
from aiovl.client import _reply_markup


class KeyboardBuilderTests(unittest.TestCase):
    def test_inline_and_reply_export_real_contract(self):
        inline = InlineKeyboardBuilder()
        self.assertIs(inline.button(text="OK", callback_data="ok"), inline)
        self.assertEqual(inline.as_markup(), {"type": "inline", "rows": [[{"text": "OK", "callbackData": "ok"}]]})
        self.assertEqual(ReplyKeyboardBuilder().button(text="Help").as_markup(),
                         {"type": "reply", "rows": [[{"text": "Help"}]]})

    def test_adjust_last_width_or_repeat_preserves_button_order(self):
        for repeat, expected in ((False, [2, 3, 3, 2]), (True, [2, 3, 2, 3])):
            builder = InlineKeyboardBuilder()
            for index in range(10):
                builder.button(text=str(index), callback_data=str(index))
            self.assertIs(builder.adjust(2, 3, repeat=repeat), builder)
            rows = builder.as_markup()["rows"]
            self.assertEqual([len(row) for row in rows], expected)
            self.assertEqual([button["text"] for row in rows for button in row], [str(i) for i in range(10)])

    def test_explicit_row_width_and_input_output_ownership(self):
        original = {"text": "A"}
        builder = ReplyKeyboardBuilder().row(original, {"text": "B"}, {"text": "C"}, width=2)
        original["text"] = "changed"
        output = builder.as_markup()
        output["rows"][0][0]["text"] = "changed too"
        self.assertEqual(builder.as_markup()["rows"], [[{"text": "A"}, {"text": "B"}], [{"text": "C"}]])

    def test_row_never_merges_with_the_previous_explicit_row(self):
        builder = ReplyKeyboardBuilder().button(text="A").row({"text": "B"}, {"text": "C"})
        self.assertEqual([len(row) for row in builder.as_markup()["rows"]], [1, 2])

    def test_empty_keyboards_and_rows_fail_instead_of_removing_keyboard(self):
        for kind in (InlineKeyboardBuilder, ReplyKeyboardBuilder):
            builder = kind()
            self.assertIs(builder.adjust(1), builder)
            with self.assertRaises(CloudBotValidationError):
                builder.as_markup()
            with self.assertRaises(CloudBotValidationError):
                builder.row()

    def test_bad_widths_types_and_empty_adjust_are_rejected(self):
        for size in (0, -1, 9, True, 1.0, "2", None):
            builder = ReplyKeyboardBuilder().button(text="A")
            before = builder.as_markup()
            for mutate in (lambda: builder.adjust(size), lambda: builder.row({"text": "B"}, width=size)):
                with self.assertRaises(CloudBotValidationError):
                    mutate()
                self.assertEqual(builder.as_markup(), before)
        for args, kwargs in (((), {}), ((1,), {"repeat": 1})):
            with self.assertRaises(CloudBotValidationError):
                ReplyKeyboardBuilder().adjust(*args, **kwargs)

    def test_contract_row_total_and_layout_limits_are_atomic(self):
        builder = ReplyKeyboardBuilder()
        for index in range(48):
            builder.button(text=str(index))
        before = builder.as_markup()
        with self.assertRaises(CloudBotValidationError):
            builder.button(text="49")
        with self.assertRaises(CloudBotValidationError):
            builder.adjust(1)
        self.assertEqual(builder.as_markup(), before)
        builder.adjust(6)
        self.assertEqual(len(builder.as_markup()["rows"]), 8)
        with self.assertRaises(CloudBotValidationError):
            builder.row({"text": "new"})

    def test_labels_callback_utf8_and_unsupported_fields_use_existing_validator(self):
        for text in ("", "a" * 65, "line\nfeed", "\x7f", "\ud800"):
            with self.assertRaises(CloudBotValidationError):
                ReplyKeyboardBuilder().button(text=text)
        for data in ("", "é" * 33, "\n", "\ud800"):
            with self.assertRaises(CloudBotValidationError):
                InlineKeyboardBuilder().button(text="A", callback_data=data)
        builder = InlineKeyboardBuilder().button(text="A", callback_data="é" * 32)
        self.assertEqual(builder.as_markup(), _reply_markup(builder.as_markup()))
        for wrong in ({"text": "A", "url": "https://example.invalid"},
                      {"text": "A", "callback_data": "a"}, {"text": "A"}):
            with self.assertRaises(CloudBotValidationError):
                InlineKeyboardBuilder().row(wrong)
        with self.assertRaises(CloudBotValidationError):
            ReplyKeyboardBuilder().row({"text": "A", "callbackData": "a"})

    def test_normalized_markup_byte_limit_is_enforced_before_mutation(self):
        builder = InlineKeyboardBuilder()
        rejected = False
        for _ in range(48):
            before = copy.deepcopy(builder._rows)
            try:
                builder.button(text="😀" * 64, callback_data="x" * 64)
            except CloudBotValidationError:
                self.assertEqual(builder._rows, before)
                rejected = True
                break
        self.assertTrue(rejected)
        self.assertLessEqual(len(json.dumps(builder.as_markup(), ensure_ascii=False, separators=(",", ":")).encode()), 8192)

    def test_builder_markup_goes_through_bot_send_validation_and_wire_mapping(self):
        calls = []
        async def transport(method, path, headers, body, timeout):
            calls.append(json.loads(body))
            return {"ok": True, "result": {"replyMarkup": calls[-1]["replyMarkup"]}}
        async def run():
            bot = Bot("synthetic-token-0123456789", transport=transport, base_url="https://example.invalid")
            markup = InlineKeyboardBuilder().button(text="Go", callback_data="go").as_markup()
            await bot.send_message("bot_example_01", {"kind": "private", "id": "chat_example"},
                                   "Choose", request_id="synthetic:1", reply_markup=markup)
        asyncio.run(run())
        self.assertEqual(calls[0]["replyMarkup"], {"type": "inline", "rows": [[{"text": "Go", "callbackData": "go"}]]})

    def test_repr_does_not_include_button_contents(self):
        builder = InlineKeyboardBuilder().button(text="Synthetic private label", callback_data="synthetic-private-data")
        self.assertNotIn("private", repr(builder))
