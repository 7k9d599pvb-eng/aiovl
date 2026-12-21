"""Dependency-free builders for the bounded VLook keyboard contract."""

from __future__ import annotations

from collections.abc import Mapping
from itertools import chain, cycle, repeat as repeat_last
from typing import Any

from .client import CloudBotValidationError, _reply_markup


def _width(value: int) -> int:
    if type(value) is not int or not 1 <= value <= 8:
        raise CloudBotValidationError("Keyboard row width must be between 1 and 8.")
    return value


class _KeyboardBuilder:
    _kind: str

    def __init__(self) -> None:
        self._rows: list[list[dict[str, str]]] = []

    def _commit(self, rows: list[list[Mapping[str, Any]]]):
        # Normalize copies and enforce all wire limits before publishing a mutation.
        self._rows = _reply_markup({"type": self._kind, "rows": rows})["rows"]
        return self

    def _button(self, value: dict[str, str]):
        rows = [list(row) for row in self._rows]
        if not rows or len(rows[-1]) == 8:
            rows.append([])
        rows[-1].append(value)
        return self._commit(rows)

    def row(self, *buttons: Mapping[str, Any], width: int = 8):
        """Append explicit VLook button dictionaries, split at width (1..8)."""
        width = _width(width)
        if not buttons:
            raise CloudBotValidationError("A keyboard row requires a button.")
        return self._commit([*self._rows, *[list(buttons[i:i + width]) for i in range(0, len(buttons), width)]])

    def adjust(self, *sizes: int, repeat: bool = False):
        """Reflow in order; repeat the last width, or cycle all widths with repeat=True."""
        if not sizes or type(repeat) is not bool:
            raise CloudBotValidationError("Invalid keyboard adjustment.")
        for size in sizes:
            _width(size)
        if not self._rows:
            return self
        buttons = list(chain.from_iterable(self._rows))
        widths = cycle(sizes) if repeat else chain(sizes, repeat_last(sizes[-1]))
        rows, position = [], 0
        while position < len(buttons):
            width = next(widths)
            rows.append(buttons[position:position + width])
            position += width
        return self._commit(rows)

    def as_markup(self) -> dict[str, Any]:
        """Return a fresh validated dictionary. Empty keyboards are invalid."""
        return _reply_markup({"type": self._kind, "rows": self._rows})

    def __repr__(self) -> str:
        return f"{type(self).__name__}(buttons=<redacted>)"


class InlineKeyboardBuilder(_KeyboardBuilder):
    """Inline callback buttons only; Telegram URL/pay/web-app fields are unsupported."""
    _kind = "inline"

    def button(self, *, text: str, callback_data: str) -> InlineKeyboardBuilder:
        return self._button({"text": text, "callbackData": callback_data})


class ReplyKeyboardBuilder(_KeyboardBuilder):
    """Text reply buttons only; export with as_markup() before sending."""
    _kind = "reply"

    def button(self, *, text: str) -> ReplyKeyboardBuilder:
        return self._button({"text": text})


__all__ = ["InlineKeyboardBuilder", "ReplyKeyboardBuilder"]
