from aiogram.types import (
    InputRichMessage,
    InputRichBlockTable,
    InputRichBlockSectionHeading,
    RichBlockTableCell,
)


def _cell(text, *, align="left", valign="middle", is_header=False):
    return RichBlockTableCell(
        align=align,
        valign=valign,
        text="" if text is None else str(text),
        is_header=True if is_header else None,
    )


def build_table_message(title: str, headers: list[str], rows: list[list], *, is_bordered: bool = True, is_striped: bool = True) -> InputRichMessage:
    cells = []
    if headers:
        cells.append([_cell(h, align="center", is_header=True) for h in headers])
    for row in rows:
        cells.append([_cell(v) for v in row])

    blocks = []
    if title:
        blocks.append(InputRichBlockSectionHeading(text=title, size=3))
    blocks.append(
        InputRichBlockTable(
            cells=cells,
            is_bordered=is_bordered,
            is_striped=is_striped,
            is_compact=True,
        )
    )
    return InputRichMessage(blocks=blocks)


async def send_table(message, title: str, headers: list[str], rows: list[list]) -> None:
    rich = build_table_message(title, headers, rows)
    try:
        await message.bot.send_rich_message(chat_id=message.chat.id, rich_message=rich)
        return
    except Exception:
        pass

    lines = [f"<b>{title}</b>", ""]
    if headers:
        lines.append(" | ".join(str(h) for h in headers))
        lines.append("-" * 24)
    for row in rows:
        lines.append(" | ".join(str(v) for v in row))
    await message.answer("\n".join(lines), parse_mode="HTML")


def format_ban_type(ban_type: str) -> str:
    mapping = {
        "permanent_ban": "Перманентный бан",
        "admin_temporary_ban": "Бан",
        "moderator_ban": "Бан",
        "temp_ban": "Бан",
        "admin_mute": "Мут",
        "mute": "Мут",
        "warn_limit": "Бан (лимит варнов)",
        "warning": "Предупреждение",
        "lobby_leave": "Бан (выход из лобби)",
    }
    return mapping.get((ban_type or "").strip(), ban_type or "—")


def tg_username(user) -> str:
    username = getattr(user, "username", None)
    if username:
        return f"@{username}"
    tg_id = getattr(user, "telegram_id", None)
    return f"id:{tg_id}" if tg_id is not None else "—"
