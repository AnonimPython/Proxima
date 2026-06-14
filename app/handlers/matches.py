'''
FILE FOR WORK WITH CREATING MATCHES AND REGISTER THEM
'''

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
import random
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from sqlmodel import Session, select
from app.database.models import engine, UsersSchema, GameProfilesSchema, MatchesSchema, FoundMatchSchema, UserBansSchema
from app.localization import translate
from app.logger import logger

router = Router()
moscow_tz = ZoneInfo("Europe/Moscow")

# Конфигурация лобби: номер → макс игроков | Lobby config: number → max players
LOBBY_CONFIG = {
    "1": 10,
    "2": 10,
    "3": 10,
    "4": 10,
    "5": 4,
}

# Хранилище для активных лобби
active_lobbies = {}
'''
# Пример структуры одного лобби | Example of one lobby structure:
# active_lobbies["1"] = {
#     'players': ["Player1", "Player2", "Player3"],  # Ники игроков | Player nicknames
#     'player_ids': [123, 456, 789],                 # Telegram ID игроков | Player Telegram IDs
#     'player_profiles': {                           # Профили игроков из БД | Player profiles from DB
#         123: GameProfilesSchema_object,
#         456: GameProfilesSchema_object
#     },
#     'status': 'waiting',                           # Статус лобби | Lobby status
#     'captains': [123, 456],                        # ID капитанов | Captain IDs
#     'messages': [                                  # Сообщения у каждого игрока | Messages for each player
#         {
#             'user_id': 123,
#             'message_id': 1001,
#             'chat_id': 123456789
#         },
#         {
#             'user_id': 456,
#             'message_id': 1002,
#             'chat_id': 987654321
#         }
#     ]
# }
'''


map_selections = {}


# Проверка - забанен ли пользователь | Check if user is banned
def is_user_banned(user_id: int) -> bool:
    try:
        with Session(engine) as session:
            user_stmt = select(UsersSchema).where(UsersSchema.telegram_id == user_id)
            user = session.exec(user_stmt).first()

            if not user:
                return False

            ban_stmt = select(UserBansSchema).where(
                UserBansSchema.user_id == user.user_id,
                UserBansSchema.is_active == True
            )
            active_ban = session.exec(ban_stmt).first()

            if active_ban and active_ban.unbanned_at.replace(tzinfo=moscow_tz) > datetime.now(moscow_tz):
                return True
            return False
    except Exception as e:
        logger.error(f"Ошибка проверки бана: {e}")
        return False

def ban_user(user_id: int, ban_type: str = "lobby_leave", reason: str = "Выход из заполненного лобби", minutes: int = 1):
    with Session(engine) as session:
        user_stmt = select(UsersSchema).where(UsersSchema.telegram_id == user_id)
        user = session.exec(user_stmt).first()

        if user:
            banned_by = user.user_id
            new_ban = UserBansSchema(
                user_id=user.user_id,
                banned_by=banned_by,
                ban_type=ban_type,
                reason=reason,
                duration_minutes=minutes,
                unbanned_at=datetime.now(moscow_tz) + timedelta(minutes=minutes)
            )
            session.add(new_ban)
            session.commit()

def get_lobby_player_count(lobby_number: str) -> int:
    lobby_data = active_lobbies.get(lobby_number, {})
    return len(lobby_data.get('players', []))

async def update_lobby_messages(
        bot,
        lobby_number: str,
        is_full: bool = False,
        captain_nicknames: list = None,
    ):
    lobby_data = active_lobbies.get(lobby_number)
    if not lobby_data:
        return

    current_players = len(lobby_data['players'])
    max_players = lobby_data.get('max_players', 10)

    cancel_builder = InlineKeyboardBuilder()
    cancel_builder.button(
        text=translate('buttons.leave_lobby', 0),
        callback_data=f"leave_lobby_{lobby_number}"
    )

    if is_full and captain_nicknames:
        message_text = (
            f"{translate('matches.lobby_full.title', 0, lobby_number=lobby_number)}\n\n"
            f"{translate('matches.lobby_full.players_full', 0, max_players=max_players)}\n"
            + "\n".join([f"• {player}" for player in lobby_data['players']]) +
            f"\n\n{translate('matches.lobby_full.captains_selected', 0)}\n"
            f"• {captain_nicknames[0]} (Команда А)\n"
            f"• {captain_nicknames[1]} (Команда Б)\n\n"
            f"{translate('matches.lobby_full.map_selection', 0)}"
        )
    else:
        message_text = (
            f"{translate('matches.lobby_waiting.selected', 0, lobby_number=lobby_number)}\n\n"
            f"{translate('matches.lobby_waiting.players_count', 0, current_players=current_players, max_players=max_players)}\n"
            + "\n".join([f"• {player}" for player in lobby_data['players']]) +
            f"\n\n{translate('matches.lobby_waiting.waiting', 0)}"
        )

    for message_info in lobby_data.get('messages', []):
        try:
            await bot.edit_message_text(
                chat_id=message_info['chat_id'],
                message_id=message_info['message_id'],
                text=message_text,
                reply_markup=cancel_builder.as_markup(),
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Ошибка обновления сообщения для user_id {message_info['user_id']}: {e}")

async def update_lobby_list(bot):
    """Обновляет список лобби для всех пользователей | Refresh lobby list"""
    logger.info("🔄 Обновлен список лобби:")
    for lobby_num_str, max_players in LOBBY_CONFIG.items():
        count = get_lobby_player_count(lobby_num_str)
        logger.info(f"Lobby {lobby_num_str}: {count}/{max_players} игроков")

@router.message(Command("lobby"))
async def lobby_handler(message: Message):
    """Показ доступных лобби | Show available lobbies"""
    user_id = message.from_user.id

    # Проверяем, в каком лобби находится пользователь | Check which lobby user is in
    user_current_lobby = None
    for lobby_number, lobby_data in active_lobbies.items():
        if user_id in lobby_data.get('player_ids', []):
            user_current_lobby = lobby_number
            break

    # Если уже в лобби — выходим | If already in lobby — leave
    if user_current_lobby:
        lobby_data = active_lobbies[user_current_lobby]

        if user_id in lobby_data['player_ids']:
            index = lobby_data['player_ids'].index(user_id)
            lobby_data['players'].pop(index)
            lobby_data['player_ids'].pop(index)
            lobby_data['messages'] = [msg for msg in lobby_data.get('messages', []) if msg['user_id'] != user_id]

            if user_id in lobby_data.get('captains', []):
                available_players = [pid for pid in lobby_data['player_ids'] if pid != user_id]
                if available_players:
                    lobby_data['captains'] = random.sample(available_players, min(2, len(available_players)))

            if len(lobby_data.get('players', [])) == 0:
                if user_current_lobby in active_lobbies:
                    del active_lobbies[user_current_lobby]
                if user_current_lobby in map_selections:
                    del map_selections[user_current_lobby]
            else:
                await update_lobby_messages(message.bot, user_current_lobby)

        await message.answer(
            translate('matches.already_in_lobby', user_id, lobby_number=user_current_lobby),
            parse_mode="HTML"
        )

    # Проверяем бан | Check ban
    if is_user_banned(user_id):
        await message.answer(
            translate('matches.banned', user_id),
            parse_mode="HTML"
        )
        return

    builder = InlineKeyboardBuilder()

    for lobby_num_str, max_players in LOBBY_CONFIG.items():
        count = get_lobby_player_count(lobby_num_str)
        if count >= max_players:
            builder.button(
                text=f"🎮 Lobby {lobby_num_str} • {max_players}/{max_players} 🔒",
                callback_data=f"lobby_full_{lobby_num_str}",
            )
        else:
            builder.button(
                text=f"🎮 Lobby {lobby_num_str} • {count}/{max_players}",
                callback_data=f"join_lobby_{lobby_num_str}",
            )

    builder.adjust(2)

    lobby_descriptions = {
        "1": translate('matches.lobby_list.ranked_match', user_id),
        "2": translate('matches.lobby_list.ranked_match', user_id),
        "3": translate('matches.lobby_list.ranked_match', user_id),
        "4": translate('matches.lobby_list.ranked_match', user_id),
        "5": translate('matches.lobby_list.ranked_match', user_id),
    }

    lobby_text = f"{translate('matches.lobby_list.title', user_id)}\n\n"

    for lobby_num_str, max_players in LOBBY_CONFIG.items():
        count = get_lobby_player_count(lobby_num_str)
        status = translate('matches.lobby_list.full', user_id) if count >= max_players else translate('matches.lobby_list.open', user_id)
        lobby_text += f"🎯 <b>Lobby {lobby_num_str}</b> • {lobby_descriptions[lobby_num_str]} • {status}\n"
        lobby_text += f"👥 {count}/{max_players} {translate('matches.lobby_list.players', user_id)}\n\n"

    lobby_text += translate('matches.lobby_list.description', user_id)

    await message.answer(
        lobby_text,
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("lobby_full_"))
async def handle_lobby_full(callback: CallbackQuery):
    await callback.answer(translate('matches.lobby_is_full', callback.from_user.id), show_alert=True)

@router.callback_query(F.data.startswith("join_lobby_"))
async def handle_lobby_join(callback: CallbackQuery, state: FSMContext):
    lobby_number = callback.data.split("_")[2]
    user_id = callback.from_user.id

    if is_user_banned(user_id):
        await callback.answer(translate('matches.banned_alert', user_id), show_alert=True)
        return

    await callback.message.delete()

    with Session(engine) as session:
        user_stmt = select(UsersSchema).where(UsersSchema.telegram_id == user_id)
        user = session.exec(user_stmt).first()

        if user:
            profile_stmt = select(GameProfilesSchema).where(GameProfilesSchema.user_id == user.user_id)
            user_profile = session.exec(profile_stmt).first()
            current_user_nickname = user_profile.nickname if user_profile else user.first_name
        else:
            current_user_nickname = callback.from_user.first_name or translate('generic.player', user_id)

    if lobby_number not in active_lobbies:
        max_players = LOBBY_CONFIG.get(lobby_number, 10)
        active_lobbies[lobby_number] = {
            'players': [],
            'player_ids': [],
            'player_profiles': {},
            'status': 'waiting',
            'captains': [],
            'messages': [],
            'max_players': max_players,
        }

    lobby_data = active_lobbies[lobby_number]

    if len(lobby_data['players']) >= lobby_data['max_players']:
        await callback.message.answer(translate('matches.lobby_join_error', user_id))
        return

    if user_id in lobby_data['player_ids']:
        await callback.message.answer(translate('matches.lobby_already_joined', user_id))
        return

    lobby_data['players'].append(current_user_nickname)
    lobby_data['player_ids'].append(user_id)

    if user and user_profile:
        lobby_data['player_profiles'][user_id] = user_profile

    current_players = len(lobby_data['players'])

    cancel_builder = InlineKeyboardBuilder()
    cancel_builder.button(
        text=translate('buttons.leave_lobby', user_id),
        callback_data=f"leave_lobby_{lobby_number}"
    )

    lobby_message = await callback.message.answer(
        f"{translate('matches.lobby_waiting.selected', user_id, lobby_number=lobby_number)}\n\n"
        f"{translate('matches.lobby_waiting.players_count', user_id, current_players=current_players, max_players=lobby_data['max_players'])}\n"
        + "\n".join([f"• {player}" for player in lobby_data['players']]) +
        f"\n\n{translate('matches.lobby_waiting.joined_as', user_id, nickname=current_user_nickname)}\n"
        f"{translate('matches.lobby_waiting.waiting', user_id)}",
        reply_markup=cancel_builder.as_markup(),
        parse_mode="HTML"
    )

    lobby_data['messages'].append({
        'user_id': user_id,
        'message_id': lobby_message.message_id,
        'chat_id': lobby_message.chat.id
    })

    await update_lobby_messages(callback.bot, lobby_number)
    await update_lobby_list(callback.bot)

    # Если лобби заполнено — выбираем капитанов и начинаем выбор карт
    if current_players >= lobby_data['max_players']:
        captains = random.sample(lobby_data['player_ids'], 2)
        lobby_data['captains'] = captains
        lobby_data['status'] = 'full'

        captain_nicknames = []
        for captain_id in captains:
            if captain_id in lobby_data['player_profiles']:
                captain_nicknames.append(lobby_data['player_profiles'][captain_id].nickname)
            else:
                captain_nicknames.append(f"{translate('generic.player', user_id)} {captain_id}")

        await update_lobby_messages(callback.bot, lobby_number, is_full=True, captain_nicknames=captain_nicknames)

        await start_map_selection(callback.bot, lobby_number)


async def start_map_selection(bot, lobby_number: str):
    """
        Запуск процесса выбора карт
        Starting the card selection process
    """

    lobby_data = active_lobbies[lobby_number]

    map_selections[lobby_number] = {
        'captains': lobby_data['captains'].copy(),
        'current_turn': 0,
        'available_maps': ["Sandstone", "Breeze", "Dune", "Hanami", "Province", "Rust", "Zone 7"],
        'banned_maps': [],
        'bot': bot,
    }
    await show_map_selection_interface(bot, lobby_number)


async def show_map_selection_interface(bot, lobby_number: str):
    """
        Показ интерфейса выбора карт
        Showing the card selection interface
    """

    selection_data = map_selections.get(lobby_number)
    lobby_data = active_lobbies.get(lobby_number, {})

    if not selection_data:
        return

    captain_names = {}
    for captain_id in selection_data['captains']:
        if captain_id in lobby_data.get('player_profiles', {}):
            captain_names[captain_id] = lobby_data['player_profiles'][captain_id].nickname
        else:
            captain_names[captain_id] = f"{translate('generic.player', 0)} {captain_id}"

    current_captain_id = selection_data['captains'][selection_data['current_turn']]
    current_captain_name = captain_names.get(current_captain_id, translate('generic.captain', 0))

    # Клавиатура для капитана: баны + выход
    captain_builder = InlineKeyboardBuilder()
    for map_name in selection_data['available_maps']:
        captain_builder.button(
            text=translate('buttons.ban_map', 0, map_name=map_name),
            callback_data=f"ban_map_{lobby_number}:{map_name}"
        )
    captain_builder.button(
        text=translate('buttons.leave_lobby', 0),
        callback_data=f"leave_lobby_{lobby_number}"
    )
    captain_builder.adjust(2)

    # Клавиатура для остальных: только выход
    leave_builder = InlineKeyboardBuilder()
    leave_builder.button(
        text=translate('buttons.leave_lobby', 0),
        callback_data=f"leave_lobby_{lobby_number}"
    )

    status_text = (
        f"{translate('matches.map_selection.title', 0, lobby_number=lobby_number)}\n\n"
        f"{translate('matches.map_selection.captains', 0)}\n"
        f"• Команда А: {captain_names[selection_data['captains'][0]]}\n"
        f"• Команда Б: {captain_names[selection_data['captains'][1]]}\n\n"
        f"{translate('matches.map_selection.current_turn', 0, captain_name=current_captain_name)}\n"
        f"{translate('matches.map_selection.available_maps', 0, maps=', '.join(selection_data['available_maps']))}\n"
        f"{translate('matches.map_selection.banned_maps', 0, maps=', '.join(selection_data['banned_maps']) or translate('matches.map_selection.no_banned', 0))}\n\n"
        f"{translate('matches.map_selection.instruction', 0)}"
    )

    for msg_info in lobby_data.get('messages', []):
        try:
            if msg_info['user_id'] == current_captain_id:
                await bot.edit_message_text(
                    chat_id=msg_info['chat_id'],
                    message_id=msg_info['message_id'],
                    text=status_text,
                    reply_markup=captain_builder.as_markup(),
                    parse_mode="HTML"
                )
            else:
                await bot.edit_message_text(
                    chat_id=msg_info['chat_id'],
                    message_id=msg_info['message_id'],
                    text=status_text,
                    reply_markup=leave_builder.as_markup(),
                    parse_mode="HTML"
                )
        except Exception as e:
            logger.error(f"Ошибка обновления выбора карт для user_id {msg_info['user_id']}: {e}")


@router.callback_query(F.data.startswith("ban_map_"))
async def handle_map_ban(callback: CallbackQuery):
    # Разбираем callback_data: ban_map_{lobby}:{map_name}
    raw = callback.data.split("_", 2)
    if len(raw) < 3:
        return
    info = raw[2].split(":", 1)
    lobby_number = info[0]
    map_name = info[1] if len(info) > 1 else ""

    user_id = callback.from_user.id

    selection_data = map_selections.get(lobby_number)

    if not selection_data:
        await callback.answer(translate('matches.lobby_data_not_found', user_id))
        return

    current_captain_id = selection_data['captains'][selection_data['current_turn']]

    if user_id != current_captain_id:
        await callback.answer(translate('matches.not_your_turn', user_id))
        return

    if map_name in selection_data['available_maps']:
        selection_data['available_maps'].remove(map_name)
        selection_data['banned_maps'].append(map_name)

        await callback.answer(translate('matches.map_banned', user_id, map_name=map_name))

        selection_data['current_turn'] = 1 - selection_data['current_turn']

        if len(selection_data['available_maps']) == 1:
            final_map = selection_data['available_maps'][0]
            await finish_map_selection(callback.bot, lobby_number, final_map)
        else:
            await show_map_selection_interface(callback.bot, lobby_number)


@router.callback_query(F.data.startswith("leave_lobby_"))
async def handle_leave_lobby(callback: CallbackQuery):
    """
        Выход из лобби с системой банов
        Exiting the lobby with the ban system
    """

    lobby_number = callback.data.split("_")[2]
    user_id = callback.from_user.id

    lobby_data = active_lobbies.get(lobby_number, {})

    if len(lobby_data.get('players', [])) >= lobby_data.get('max_players', 10):
        ban_user(user_id, "lobby_leave", "Выход из заполненного лобби")

        await callback.message.edit_text(
            translate('matches.leave_banned', user_id),
            parse_mode="HTML"
        )
    else:
        await callback.message.edit_text(
            translate('matches.leave_normal', user_id),
            parse_mode="HTML"
        )

    if user_id in lobby_data.get('player_ids', []):
        index = lobby_data['player_ids'].index(user_id)
        lobby_data['players'].pop(index)
        lobby_data['player_ids'].pop(index)

        lobby_data['messages'] = [msg for msg in lobby_data.get('messages', []) if msg['user_id'] != user_id]

        if user_id in lobby_data.get('captains', []):
            available_players = [pid for pid in lobby_data['player_ids'] if pid != user_id]
            if available_players:
                lobby_data['captains'] = random.sample(available_players, min(2, len(available_players)))

    await update_lobby_messages(callback.bot, lobby_number)

    await update_lobby_list(callback.bot)

    if len(lobby_data.get('players', [])) == 0:
        if lobby_number in active_lobbies:
            del active_lobbies[lobby_number]
        if lobby_number in map_selections:
            del map_selections[lobby_number]


async def finish_map_selection(bot, lobby_number: str, final_map: str):
    """
        Завершение выбора карты с сохранением в БД
        Completing the card selection with saving to the database
    """

    lobby_data = active_lobbies.get(lobby_number, {})
    real_players = lobby_data.get('players', [])
    player_ids = lobby_data.get('player_ids', [])
    max_players = lobby_data.get('max_players', 10)
    half = max_players // 2

    # Разделяем игроков на две команды (первые half — КТ, вторые half — Т)
    team_ct = real_players[:half]
    team_t = real_players[half:]

    captain_names = {}
    host_game_id = translate('generic.host_not_found', 0)

    with Session(engine) as session:
        for i, captain_id in enumerate(lobby_data.get('captains', [])):
            if captain_id in lobby_data.get('player_profiles', {}):
                profile = lobby_data['player_profiles'][captain_id]
                captain_names[captain_id] = profile.nickname
                if i == 0:
                    host_game_id = profile.game_id
            else:
                user_stmt = select(UsersSchema).where(UsersSchema.telegram_id == captain_id)
                user = session.exec(user_stmt).first()

                if user:
                    profile_stmt = select(GameProfilesSchema).where(GameProfilesSchema.user_id == user.user_id)
                    profile = session.exec(profile_stmt).first()

                    if profile:
                        captain_names[captain_id] = profile.nickname
                        if i == 0:
                            host_game_id = profile.game_id
                    else:
                        captain_names[captain_id] = user.first_name
                else:
                    captain_names[captain_id] = f"{translate('generic.player', 0)} {captain_id}"

        lobby_id = int(datetime.now().strftime("%m%d%H%M%S"))

        new_match = MatchesSchema(
            map_name=final_map,
            status="created",
            lobby_id=lobby_id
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
            game_started_at=datetime.now(moscow_tz)
        )
        session.add(found_match)
        session.commit()

    final_text = (
        f"{translate('matches.game_created.title', 0)}\n\n"
        f"{translate('matches.game_created.game_number', 0, match_id=match_id)}\n"
        f"{translate('matches.game_created.map', 0, map_name=final_map)}\n"
        f"{translate('matches.game_created.host', 0, host_id=host_game_id)}\n"
        f"{translate('matches.game_created.captains', 0, captain_a=captain_names[lobby_data['captains'][0]], captain_b=captain_names[lobby_data['captains'][1]])}\n"
        f"{translate('matches.game_created.lobby_id', 0, lobby_id=lobby_id)}\n\n"
        f"{translate('matches.game_created.team_ct', 0)}\n" + "\n".join([f"  • {player}" for player in team_ct]) + f"\n\n"
        f"{translate('matches.game_created.team_t', 0)}\n" + "\n".join([f"  • {player}" for player in team_t]) + f"\n\n"
        f"{translate('matches.game_created.good_luck', 0)}"
    )

    # Отправляем финальное сообщение всем игрокам в лобби
    for message_info in lobby_data.get('messages', []):
        try:
            await bot.edit_message_text(
                chat_id=message_info['chat_id'],
                message_id=message_info['message_id'],
                text=final_text,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Ошибка отправки финального сообщения для user_id {message_info['user_id']}: {e}")

    if lobby_number in active_lobbies:
        del active_lobbies[lobby_number]
    if lobby_number in map_selections:
        del map_selections[lobby_number]
