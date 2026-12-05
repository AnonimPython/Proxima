# Shared button helpers.
# Color, emoji and disabled state live in one place instead of every handler.
#
# Общие функции для кнопок.
# Цвет, эмодзи и блокировка лежат в одном месте, а не в каждом хендлере.

from __future__ import annotations

from typing import Iterable

from aiogram.enums import ButtonStyle
from aiogram.types import DisabledButton, InlineKeyboardButton, InlineKeyboardMarkup


def btn(
    text: str,
    *,
    callback_data: str | None = None,
    url: str | None = None,
    style: ButtonStyle | str | None = None,
    emoji: str | None = None,
    disabled: bool = False,
) -> InlineKeyboardButton:
    payload: dict = {"text": f"{emoji} {text}".strip() if emoji else text}
    if callback_data is not None:
        payload["callback_data"] = callback_data
    if url is not None:
        payload["url"] = url
    if style is not None:
        payload["style"] = style.value if isinstance(style, ButtonStyle) else style
    if disabled:
        payload["disabled"] = DisabledButton()
    return InlineKeyboardButton(**payload)


def inline_keyboard(
    rows: Iterable[Iterable[InlineKeyboardButton]],
    *,
    force_reply: bool = False,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[button for button in row] for row in rows],
        force_reply=force_reply,
    )
