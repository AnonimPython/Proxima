# Map selection and match creation.
# Captains ban maps one by one, then the finished match is written to the database.
#
# Выбор карт и создание матча.
# Капитаны по очереди банят карты, после чего готовый матч сохраняется в базу.

import json
from datetime import datetime

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlmodel import Session

from app.database.users import get_game_profile, get_user_by_telegram_id
from app.database.models import FoundMatchSchema, MatchesSchema, engine, moscow_tz
from app.localization import translate
from app.logger import game_logger

from .constants import MAPS
from .keyboards import build_captain_map_keyboard, build_leave_keyboard
from .state import active_lobbies, map_selections

router = Router(name="matches.map_selection")


async def start_map_selection(bot, lobby_number: str):
    lobby_data = active_lobbies[lobby_number]

    map_selections[lobby_number] = {
        "captains": lobby_data["captains"].copy(),
        "current_turn": 0,
        "available_maps": list(MAPS),
        "banned_maps": [],
        "bot": bot,
    }
    await show_map_selection_interface(bot, lobby_number)


async def show_map_selection_interface(bot, lobby_number: str):
    selection_data = map_selections.get(lobby_number)
    lobby_data = active_lobbies.get(lobby_number, {})

    if not selection_data:
        return

    captain_names = {}
    for captain_id in selection_data["captains"]:
        if captain_id in lobby_data.get("player_profiles", {}):
            captain_names[captain_id] = lobby_data["player_profiles"][captain_id].nickname
        else:
            captain_names[captain_id] = f"{translate('generic.player', 0)} {captain_id}"

    current_captain_id = selection_data["captains"][selection_data["current_turn"]]
    current_captain_name = captain_names.get(
        current_captain_id,
        translate("generic.captain", 0),
    )

    captain_keyboard = build_captain_map_keyboard(
        lobby_number,
        selection_data["available_maps"],
    )
    leave_keyboard = build_leave_keyboard(lobby_number)

    banned_maps = (
        ", ".join(selection_data["banned_maps"])
        or translate("matches.map_selection.no_banned", 0)
    )
    status_text = (
        f"{translate('matches.map_selection.title', 0, lobby_number=lobby_number)}\n\n"
        f"{translate('matches.map_selection.captains', 0)}\n"
        f"• Команда А: {captain_names[selection_data['captains'][0]]}\n"
        f"• Команда Б: {captain_names[selection_data['captains'][1]]}\n\n"
        f"{translate('matches.map_selection.current_turn', 0, captain_name=current_captain_name)}\n"
        f"{translate('matches.map_selection.available_maps', 0, maps=', '.join(selection_data['available_maps']))}\n"
        f"{translate('matches.map_selection.banned_maps', 0, maps=banned_maps)}\n\n"
        f"{translate('matches.map_selection.instruction', 0)}"
    )

    for message_info in lobby_data.get("messages", []):
        try:
            await bot.edit_message_text(
                chat_id=message_info["chat_id"],
                message_id=message_info["message_id"],
                text=status_text,
                reply_markup=(
                    captain_keyboard
                    if message_info["user_id"] == current_captain_id
                    else leave_keyboard
                ),
                parse_mode="HTML",
            )
        except Exception as error:
            game_logger.error(
                f"Ошибка обновления выбора карт для user_id {message_info['user_id']}: {error}"
            )


@router.callback_query(F.data.startswith("ban_map_"))
async def handle_map_ban(callback: CallbackQuery):
    raw = callback.data.split("_", 2)
    if len(raw) < 3:
        return

    info = raw[2].split(":", 1)
    lobby_number = info[0]
    map_name = info[1] if len(info) > 1 else ""

    user_id = callback.from_user.id
    selection_data = map_selections.get(lobby_number)

    if not selection_data:
        await callback.answer(translate("matches.lobby_data_not_found", user_id))
        return

    current_captain_id = selection_data["captains"][selection_data["current_turn"]]

    if user_id != current_captain_id:
        await callback.answer(translate("matches.not_your_turn", user_id))
        return

    if map_name in selection_data["available_maps"]:
        selection_data["available_maps"].remove(map_name)
        selection_data["banned_maps"].append(map_name)

        await callback.answer(
            translate("matches.map_banned", user_id, map_name=map_name)
        )

        selection_data["current_turn"] = 1 - selection_data["current_turn"]

        if len(selection_data["available_maps"]) == 1:
            final_map = selection_data["available_maps"][0]
            await finish_map_selection(callback.bot, lobby_number, final_map)
        else:
            await show_map_selection_interface(callback.bot, lobby_number)


async def finish_map_selection(bot, lobby_number: str, final_map: str):
    lobby_data = active_lobbies.get(lobby_number, {})
    real_players = lobby_data.get("players", [])
    player_ids = lobby_data.get("player_ids", [])
    max_players = lobby_data.get("max_players", 10)
    half = max_players // 2

    team_ct = real_players[:half]
    team_t = real_players[half:]

    captain_names = {}
    host_game_id = translate("generic.host_not_found", 0)

    for index, captain_id in enumerate(lobby_data.get("captains", [])):
        profile = lobby_data.get("player_profiles", {}).get(captain_id)
        user = None

        if not profile:
            user = get_user_by_telegram_id(captain_id)
            profile = get_game_profile(user.user_id) if user else None

        if profile:
            captain_names[captain_id] = profile.nickname
            if index == 0:
                host_game_id = profile.game_id
        else:
            captain_names[captain_id] = (
                user.first_name
                if user
                else f"{translate('generic.player', 0)} {captain_id}"
            )

    lobby_id = int(datetime.now().strftime("%m%d%H%M%S"))

    with Session(engine) as session:
        new_match = MatchesSchema(
            map_name=final_map,
            status="created",
            lobby_id=lobby_id,
        )
        session.add(new_match)
        session.commit()
        session.refresh(new_match)

        match_id = new_match.match_id

        found_match = FoundMatchSchema(
            lobby_id=lobby_id,
            players=json.dumps(player_ids),
            max_players=max_players,
            current_players=len(player_ids),
            status="finished",
            match_id=match_id,
            game_started_at=datetime.now(moscow_tz),
        )
        session.add(found_match)
        session.commit()

    game_logger.info(
        f"Создан матч #{match_id}: map={final_map}, lobby={lobby_number}, players={len(player_ids)}"
    )

    final_text = (
        f"{translate('matches.game_created.title', 0)}\n\n"
        f"{translate('matches.game_created.game_number', 0, match_id=match_id)}\n"
        f"{translate('matches.game_created.map', 0, map_name=final_map)}\n"
        f"{translate('matches.game_created.host', 0, host_id=host_game_id)}\n"
        f"{translate('matches.game_created.captains', 0, captain_a=captain_names[lobby_data['captains'][0]], captain_b=captain_names[lobby_data['captains'][1]])}\n"
        f"{translate('matches.game_created.lobby_id', 0, lobby_id=lobby_id)}\n\n"
        f"{translate('matches.game_created.team_ct', 0)}\n"
        + "\n".join([f"  • {player}" for player in team_ct])
        + f"\n\n{translate('matches.game_created.team_t', 0)}\n"
        + "\n".join([f"  • {player}" for player in team_t])
        + f"\n\n{translate('matches.game_created.good_luck', 0)}"
    )

    for message_info in lobby_data.get("messages", []):
        try:
            await bot.edit_message_text(
                chat_id=message_info["chat_id"],
                message_id=message_info["message_id"],
                text=final_text,
                parse_mode="HTML",
            )
        except Exception as error:
            game_logger.error(
                f"Ошибка отправки финального сообщения для user_id {message_info['user_id']}: {error}"
            )

    active_lobbies.pop(lobby_number, None)
    map_selections.pop(lobby_number, None)
