# Lobby handlers.
# Showing lobbies, joining, leaving and refreshing lobby messages.
#
# Хендлеры лобби.
# Показ лобби, вход, выход и обновление сообщений лобби.

import random

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.users import get_game_profile, get_user_by_telegram_id
from app.localization import translate
from app.logger import game_logger

from .bans import ban_user, is_user_banned
from .constants import LOBBY_CONFIG
from .keyboards import build_lobby_list_keyboard, build_leave_keyboard
from .map_selection import start_map_selection
from .state import active_lobbies, get_lobby_player_count, map_selections

router = Router(name="matches.lobby")


async def update_lobby_messages(
    bot,
    lobby_number: str,
    is_full: bool = False,
    captain_nicknames: list = None,
):
    lobby_data = active_lobbies.get(lobby_number)
    if not lobby_data:
        return

    current_players = len(lobby_data["players"])
    max_players = lobby_data.get("max_players", 10)

    if is_full and captain_nicknames:
        message_text = (
            f"{translate('matches.lobby_full.title', 0, lobby_number=lobby_number)}\n\n"
            f"{translate('matches.lobby_full.players_full', 0, max_players=max_players)}\n"
            + "\n".join([f"• {player}" for player in lobby_data["players"]])
            + f"\n\n{translate('matches.lobby_full.captains_selected', 0)}\n"
            f"• {captain_nicknames[0]} (Команда А)\n"
            f"• {captain_nicknames[1]} (Команда Б)\n\n"
            f"{translate('matches.lobby_full.map_selection', 0)}"
        )
    else:
        message_text = (
            f"{translate('matches.lobby_waiting.selected', 0, lobby_number=lobby_number)}\n\n"
            f"{translate('matches.lobby_waiting.players_count', 0, current_players=current_players, max_players=max_players)}\n"
            + "\n".join([f"• {player}" for player in lobby_data["players"]])
            + f"\n\n{translate('matches.lobby_waiting.waiting', 0)}"
        )

    keyboard = build_leave_keyboard(lobby_number)

    for message_info in lobby_data.get("messages", []):
        try:
            await bot.edit_message_text(
                chat_id=message_info["chat_id"],
                message_id=message_info["message_id"],
                text=message_text,
                reply_markup=keyboard,
                parse_mode="HTML",
            )
        except Exception as error:
            game_logger.error(f"Ошибка обновления сообщения для user_id {message_info['user_id']}: {error}")


async def update_lobby_list(bot):
    game_logger.info("🔄 Обновлен список лобби:")
    for lobby_number, max_players in LOBBY_CONFIG.items():
        count = get_lobby_player_count(lobby_number)
        game_logger.info(f"Lobby {lobby_number}: {count}/{max_players} игроков")


@router.message(Command("lobby"))
async def lobby_handler(message: Message):
    user_id = message.from_user.id

    user_current_lobby = None
    for lobby_number, lobby_data in active_lobbies.items():
        if user_id in lobby_data.get("player_ids", []):
            user_current_lobby = lobby_number
            break

    if user_current_lobby:
        lobby_data = active_lobbies[user_current_lobby]

        if user_id in lobby_data["player_ids"]:
            index = lobby_data["player_ids"].index(user_id)
            lobby_data["players"].pop(index)
            lobby_data["player_ids"].pop(index)
            lobby_data["messages"] = [
                item for item in lobby_data.get("messages", []) if item["user_id"] != user_id
            ]

            if user_id in lobby_data.get("captains", []):
                available_players = [player_id for player_id in lobby_data["player_ids"] if player_id != user_id]
                if available_players:
                    lobby_data["captains"] = random.sample(
                        available_players, min(2, len(available_players))
                    )

            if len(lobby_data.get("players", [])) == 0:
                active_lobbies.pop(user_current_lobby, None)
                map_selections.pop(user_current_lobby, None)
            else:
                await update_lobby_messages(message.bot, user_current_lobby)

        await message.answer(
            translate("matches.already_in_lobby", user_id, lobby_number=user_current_lobby),
            parse_mode="HTML",
        )

    if is_user_banned(user_id):
        await message.answer(translate("matches.banned", user_id), parse_mode="HTML")
        return

    lobby_descriptions = {
        lobby_number: translate("matches.lobby_list.ranked_match", user_id)
        for lobby_number in LOBBY_CONFIG
    }

    lobby_text = f"{translate('matches.lobby_list.title', user_id)}\n\n"

    for lobby_number, max_players in LOBBY_CONFIG.items():
        count = get_lobby_player_count(lobby_number)
        status = (
            translate("matches.lobby_list.full", user_id)
            if count >= max_players
            else translate("matches.lobby_list.open", user_id)
        )
        lobby_text += (
            f"🎯 <b>Lobby {lobby_number}</b> • {lobby_descriptions[lobby_number]} • {status}\n"
        )
        lobby_text += f"👥 {count}/{max_players} {translate('matches.lobby_list.players', user_id)}\n\n"

    lobby_text += translate("matches.lobby_list.description", user_id)

    await message.answer(
        lobby_text,
        reply_markup=build_lobby_list_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("lobby_full_"))
async def handle_lobby_full(callback: CallbackQuery):
    await callback.answer(
        translate("matches.lobby_is_full", callback.from_user.id),
        show_alert=True,
    )


@router.callback_query(F.data.startswith("join_lobby_"))
async def handle_lobby_join(callback: CallbackQuery, state: FSMContext):
    lobby_number = callback.data.split("_")[2]
    user_id = callback.from_user.id

    if is_user_banned(user_id):
        await callback.answer(translate("matches.banned_alert", user_id), show_alert=True)
        return

    await callback.message.delete()

    user = get_user_by_telegram_id(user_id)
    user_profile = get_game_profile(user.user_id) if user else None

    if user_profile:
        current_user_nickname = user_profile.nickname
    elif user:
        current_user_nickname = user.first_name
    else:
        current_user_nickname = callback.from_user.first_name or translate("generic.player", user_id)

    if lobby_number not in active_lobbies:
        max_players = LOBBY_CONFIG.get(lobby_number, 10)
        active_lobbies[lobby_number] = {
            "players": [],
            "player_ids": [],
            "player_profiles": {},
            "status": "waiting",
            "captains": [],
            "messages": [],
            "max_players": max_players,
        }

    lobby_data = active_lobbies[lobby_number]

    if len(lobby_data["players"]) >= lobby_data["max_players"]:
        await callback.message.answer(translate("matches.lobby_join_error", user_id))
        return

    if user_id in lobby_data["player_ids"]:
        await callback.message.answer(translate("matches.lobby_already_joined", user_id))
        return

    lobby_data["players"].append(current_user_nickname)
    lobby_data["player_ids"].append(user_id)

    if user and user_profile:
        lobby_data["player_profiles"][user_id] = user_profile

    current_players = len(lobby_data["players"])

    lobby_message = await callback.message.answer(
        f"{translate('matches.lobby_waiting.selected', user_id, lobby_number=lobby_number)}\n\n"
        f"{translate('matches.lobby_waiting.players_count', user_id, current_players=current_players, max_players=lobby_data['max_players'])}\n"
        + "\n".join([f"• {player}" for player in lobby_data["players"]])
        + f"\n\n{translate('matches.lobby_waiting.joined_as', user_id, nickname=current_user_nickname)}\n"
        f"{translate('matches.lobby_waiting.waiting', user_id)}",
        reply_markup=build_leave_keyboard(lobby_number, user_id),
        parse_mode="HTML",
    )

    lobby_data["messages"].append(
        {
            "user_id": user_id,
            "message_id": lobby_message.message_id,
            "chat_id": lobby_message.chat.id,
        }
    )

    await update_lobby_messages(callback.bot, lobby_number)
    await update_lobby_list(callback.bot)

    if current_players >= lobby_data["max_players"]:
        captains = random.sample(lobby_data["player_ids"], 2)
        lobby_data["captains"] = captains
        lobby_data["status"] = "full"

        captain_nicknames = []
        for captain_id in captains:
            if captain_id in lobby_data["player_profiles"]:
                captain_nicknames.append(lobby_data["player_profiles"][captain_id].nickname)
            else:
                captain_nicknames.append(f"{translate('generic.player', user_id)} {captain_id}")

        await update_lobby_messages(
            callback.bot,
            lobby_number,
            is_full=True,
            captain_nicknames=captain_nicknames,
        )
        await start_map_selection(callback.bot, lobby_number)


@router.callback_query(F.data.startswith("leave_lobby_"))
async def handle_leave_lobby(callback: CallbackQuery):
    lobby_number = callback.data.split("_")[2]
    user_id = callback.from_user.id

    lobby_data = active_lobbies.get(lobby_number, {})

    if len(lobby_data.get("players", [])) >= lobby_data.get("max_players", 10):
        ban_user(user_id, "lobby_leave", "Выход из заполненного лобби")
        await callback.message.edit_text(
            translate("matches.leave_banned", user_id),
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text(
            translate("matches.leave_normal", user_id),
            parse_mode="HTML",
        )

    if user_id in lobby_data.get("player_ids", []):
        index = lobby_data["player_ids"].index(user_id)
        lobby_data["players"].pop(index)
        lobby_data["player_ids"].pop(index)
        lobby_data["messages"] = [
            item for item in lobby_data.get("messages", []) if item["user_id"] != user_id
        ]

        if user_id in lobby_data.get("captains", []):
            available_players = [player_id for player_id in lobby_data["player_ids"] if player_id != user_id]
            if available_players:
                lobby_data["captains"] = random.sample(
                    available_players, min(2, len(available_players))
                )

    await update_lobby_messages(callback.bot, lobby_number)
    await update_lobby_list(callback.bot)

    if len(lobby_data.get("players", [])) == 0:
        active_lobbies.pop(lobby_number, None)
        map_selections.pop(lobby_number, None)
