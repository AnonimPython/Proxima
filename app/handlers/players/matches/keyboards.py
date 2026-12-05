# Match keyboards.
# Lobby list, leave buttons and captain map buttons are built here.
#
# Клавиатуры матчей.
# Список лобби, кнопка выхода и баны карт собираются здесь.

from aiogram.enums import ButtonStyle
from aiogram.types import DisabledButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.localization import translate

from .constants import LOBBY_CONFIG
from .state import get_lobby_player_count


def build_leave_keyboard(lobby_number: str, telegram_id: int = 0) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translate("buttons.leave_lobby", telegram_id),
        callback_data=f"leave_lobby_{lobby_number}",
        style=ButtonStyle.DANGER,
    )
    return builder.as_markup()


def build_lobby_list_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for lobby_number, max_players in LOBBY_CONFIG.items():
        count = get_lobby_player_count(lobby_number)
        if count >= max_players:
            builder.button(
                text=f"🎮 Lobby {lobby_number} • {max_players}/{max_players} 🔒",
                callback_data=f"lobby_full_{lobby_number}",
                style=ButtonStyle.DANGER,
                disabled=DisabledButton(),
            )
        else:
            builder.button(
                text=f"🎮 Lobby {lobby_number} • {count}/{max_players}",
                callback_data=f"join_lobby_{lobby_number}",
                style=ButtonStyle.SUCCESS,
            )

    builder.adjust(2)
    return builder.as_markup()


def build_captain_map_keyboard(
    lobby_number: str,
    available_maps: list[str],
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for map_name in available_maps:
        builder.button(
            text=translate("buttons.ban_map", 0, map_name=map_name),
            callback_data=f"ban_map_{lobby_number}:{map_name}",
            style=ButtonStyle.PRIMARY,
        )

    builder.button(
        text=translate("buttons.leave_lobby", 0),
        callback_data=f"leave_lobby_{lobby_number}",
        style=ButtonStyle.DANGER,
    )
    builder.adjust(2)
    return builder.as_markup()
