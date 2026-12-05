'''
PLAYER MENU COMMANDS | КОМАНДЫ МЕНЮ ИГРОКА

/profile, /stats, /top, /history, /help, /support and reply-button handlers.
Здесь лежат /profile, /stats, /top, /history, /help, /support и обработчики кнопок.
'''
#* Regular libs | Постоянные библиотеки
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from datetime import datetime
from zoneinfo import ZoneInfo
from sqlmodel import Session, select, func
import json

from app.handlers.players.matches import lobby_handler
#* Локализация | Localization
from app.localization import translate
#* Keyboards | Клавиатуры
from app.handlers.players.keyboards import get_main_keyboard, get_game_keyboard, get_start_keyboard
#* Database | База данных
from app.database.models import (
    engine,
    UsersSchema,
    GameProfilesSchema,
    UserStatsSchema,
    WarnsSchema,
    MatchesSchema,
    FoundMatchSchema,
    MatchPlayersSchema,
)
from app.utils.access_checker import has_role, find_user_by_identifier, ROLE_HIERARCHY

router = Router()
moscow_tz = ZoneInfo("Europe/Moscow")

def get_level_info(experience: int) -> tuple[int, int]:
    """Определяем уровень и сколько нужно до следующего | Get level and exp to next"""
    if experience < 300:
        return 1, 300 - experience
    elif experience < 500:
        return 2, 500 - experience
    elif experience < 800:
        return 3, 800 - experience
    elif experience < 1200:
        return 4, 1200 - experience
    elif experience < 1500:
        return 5, 1500 - experience
    elif experience < 1900:
        return 6, 1900 - experience
    elif experience < 2300:
        return 7, 2300 - experience
    elif experience < 2600:
        return 8, 2600 - experience
    elif experience < 3000:
        return 9, 3000 - experience
    else:
        return 10, 0

def get_active_warns_count(user_id: int) -> int:
    """Считает активные варны пользователя | Count active warns"""
    with Session(engine) as session:
        now = datetime.now(moscow_tz)
        warns = session.exec(
            select(WarnsSchema).where(
                WarnsSchema.user_id == user_id,
                WarnsSchema.is_active == True,
                WarnsSchema.expires_at > now
            )
        ).all()
        return len(warns)

def get_warns_text(user_id: int) -> str:
    """Возвращает строку с количеством варнов | Get warns display string"""
    count = get_active_warns_count(user_id)
    if count == 0:
        return f"⚠️ {translate('profile_view.warns_empty', 0)}"
    return f"⚠️ {translate('profile_view.warns', 0)}: <b>{count}</b> {translate('profile_view.warns_count', 0)}"

def get_time_on_project(created_at: datetime) -> str:
    """Считает время на проекте | Calculate time on project"""
    delta = datetime.now(moscow_tz) - created_at
    days = delta.days
    hours = delta.seconds // 3600
    if days > 0:
        return f"{days} {translate('profile_view.days', 0)}"
    return f"{hours} {translate('profile_view.hours', 0)}"

def build_profile_text(telegram_id: int, target_id: int = None) -> str:
    """Собирает текст профиля | Build profile text"""
    with Session(engine) as session:
        result = session.exec(
            select(
                GameProfilesSchema.nickname,
                GameProfilesSchema.league,
                GameProfilesSchema.game_id,
                GameProfilesSchema.join_date,
                GameProfilesSchema.total_games,
                GameProfilesSchema.level,
                GameProfilesSchema.experience,
                UserStatsSchema.kills,
                UserStatsSchema.deaths,
                UserStatsSchema.kd_ratio,
                UserStatsSchema.wins,
                UserStatsSchema.losses,
                UserStatsSchema.win_rate,
                UsersSchema.created_at,
                UsersSchema.user_id,
            )
            .join(UsersSchema, GameProfilesSchema.user_id == UsersSchema.user_id)
            .join(UserStatsSchema, UserStatsSchema.user_id == UsersSchema.user_id)
            .where(UsersSchema.telegram_id == (target_id or telegram_id))
        ).first()

    if not result:
        return None

    (nickname, league, game_id, join_date, total_games, level, experience,
     kills, deaths, kd_ratio, wins, losses, win_rate, created_at, user_id) = result

    current_level, exp_to_next = get_level_info(experience)

    if current_level == 10:
        next_level_text = translate('profile.max_level', telegram_id)
    else:
        next_level_text = f"{exp_to_next} {translate('profile.elo', telegram_id)}"

    warns_text = get_warns_text(user_id)

    is_own_profile = (target_id is None or target_id == telegram_id)

    if is_own_profile:
        text = (
            f"👤 <b>{nickname}</b>\n"
            f"🏆 <b>{translate('profile.league', telegram_id)}:</b> {league.capitalize()}\n"
            f"🔢 <b>{translate('profile.id', telegram_id)}:</b> {game_id}\n"
            f"{warns_text}\n\n"

            f"⭐ <b>{translate('profile.level', telegram_id)}: {current_level}</b>\n"
            f"📊 {translate('profile.elo', telegram_id)}: {experience}\n"
            f"🎯 {translate('profile.to_next_level', telegram_id)} {current_level + 1 if current_level < 10 else 'MAX'}: {next_level_text}\n\n"

            f"⚔️ <b>{translate('profile.kd_ratio', telegram_id)}:</b> {kd_ratio:.2f}\n"
            f"🗡️ {translate('profile.kills', telegram_id)}: <b>{kills}</b>\n"
            f"💀 {translate('profile.deaths', telegram_id)}: <b>{deaths}</b>\n\n"

            f"🎯 <b>{translate('profile.games_played', telegram_id)}:</b> {total_games}\n"
            f"📊 <b>{translate('profile.win_rate', telegram_id)}:</b> {win_rate:.1f}%\n"
            f"✅ {translate('profile.wins', telegram_id)}: <b>{wins}</b> | ❌ {translate('profile.losses', telegram_id)}: <b>{losses}</b>\n\n"

            f"🏅 <b>{translate('profile.mvp', telegram_id)}:</b> 123 {translate('profile.times', telegram_id)}\n"
            f"📅 <b>{translate('profile.on_project_since', telegram_id)}:</b> {join_date.strftime('%d.%m.%Y')}"
        )
    else:
        #* Для staff показываем дополнительную информацию | Staff sees extra info
        time_on_project = get_time_on_project(created_at)
        text = (
            f"{translate('profile_view.staff_title', telegram_id, nickname=nickname)}\n\n"
            f"🏆 <b>{translate('profile.league', telegram_id)}:</b> {league.capitalize()}\n"
            f"🔢 <b>{translate('profile.id', telegram_id)}:</b> {game_id}\n"
            f"{warns_text}\n\n"

            f"{translate('profile_view.proxima_id', telegram_id)}: <b>#{user_id}</b>\n"
            f"{translate('profile_view.created', telegram_id)}: {created_at.strftime('%d.%m.%Y %H:%M')}\n"
            f"{translate('profile_view.on_project', telegram_id)}: {time_on_project}\n\n"

            f"🎯 <b>{translate('profile.games_played', telegram_id)}:</b> {total_games}\n"
            f"📊 <b>{translate('profile.win_rate', telegram_id)}:</b> {win_rate:.1f}%\n"
            f"✅ {translate('profile.wins', telegram_id)}: <b>{wins}</b> | ❌ {translate('profile.losses', telegram_id)}: <b>{losses}</b>\n\n"

            f"📅 <b>{translate('profile.on_project_since', telegram_id)}:</b> {join_date.strftime('%d.%m.%Y')}"
        )

    return text

def build_commands_text(role: str) -> str:
    """Build the command list for one role | Собирает список команд для роли"""
    player_cmds = (
        "📋 <b>Доступные команды</b>\n\n"
        "👤 <b>Основные</b>\n"
        "/start - Главное меню\n"
        "/register - Регистрация профиля\n"
        "/profile - Мой профиль\n"
        "/stats - Статистика\n"
        "/top - Топ игроков\n"
        "/history - История матчей\n"
        "/help - Помощь\n"
        "/support - Поддержка\n"
        "/commands - Список команд\n"
        "/project - О проекте\n\n"

        "🎮 <b>Игровой процесс</b>\n"
        "/lobby - Найти лобби\n"
        "/report [@ник/никнейм] [причина] - Пожаловаться на игрока\n"
        "/match_register - Загрузить скрин матча\n"
        "/clan - Управление кланом\n"
        "/rename - Сменить никнейм (500 ⭐)\n"
    )

    staff_cmds = (
        "\n👮 <b>Staff</b>\n"
        "/profile [ник] - Профиль игрока\n"
        "/warns [ник] - Варны игрока\n"
        "/mod_warn [ник] [причина] - Выдать предупреждение\n"
    )

    match_checker_cmds = (
        "\n🔍 <b>Match Checker</b>\n"
        "(команды проверки матчей в разработке)\n"
    )

    admin_cmds = (
        "\n🛡️ <b>Админ</b>\n"
        "/warn [ник] [причина] - Выдать варн\n"
        "/unwarn [ник] - Снять варн\n"
        "/warns [ник] - Варны игрока\n"
        "/permaban [ник] [причина] - Перманентный бан\n"
        "/admin_ban [ник] [время] [причина] - Временный бан\n"
        "/unban [ник] - Разбан\n"
        "/banlist - Список банов\n"
        "/banhistory [ник] - История банов\n"
        "/make_staff [ник] - Назначить staff\n"
    )

    creator_cmds = (
        "\n⭐ <b>Создатель</b>\n"
        "/alert [текст] - Массовое уведомление\n"
        "/make_admin [ник] - Назначить админа\n"
    )

    text = player_cmds
    role_level = ROLE_HIERARCHY.get(role, ROLE_HIERARCHY["player"])

    if role == "match_checker":
        text += match_checker_cmds
    if role == "staff":
        text += staff_cmds
    if role_level >= ROLE_HIERARCHY["admin"]:
        text += admin_cmds
    if role == "creator":
        text += creator_cmds

    return text


@router.message(Command("commands"))
async def commands_handler(message: Message):
    """Показать список команд по роли | Show commands by role"""
    telegram_id = message.from_user.id

    #* One DB read is enough to build the role-based list | Одного чтения БД достаточно
    with Session(engine) as session:
        user = session.exec(
            select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
        ).first()
        role = user.role if user else "player"

    await message.answer(build_commands_text(role), parse_mode="HTML")

@router.message(Command("help"))
async def help_handler(message: Message):
    """Обработчик команды помощи | Help command handler"""
    telegram_id = message.from_user.id

    await message.answer(
        f"{translate('help.title', telegram_id)}\n\n"

        f"{translate('help.profile_section', telegram_id)}\n"
        f"{translate('help.profile_command', telegram_id)}\n"
        f"{translate('help.stats_command', telegram_id)}\n\n"

        f"{translate('help.gameplay_section', telegram_id)}\n"
        f"{translate('help.lobby_command', telegram_id)}\n"
        f"{translate('help.report_command', telegram_id)}\n"
        f"{translate('help.top_command', telegram_id)}\n\n"

        f"{translate('help.links_section', telegram_id)}\n"
        f"{translate('help.rules_link', telegram_id)}\n"
        f"{translate('help.faq_link', telegram_id)}",
        disable_web_page_preview=True,
        parse_mode="HTML",
        reply_markup=get_main_keyboard(),
    )

@router.message(Command("support"))
async def support_button_handler(message: Message):
    """Обработчик команды поддержки | Support command handler"""
    telegram_id = message.from_user.id

    await message.answer(
        f"{translate('support.title', telegram_id)}\n\n"
        f"{translate('support.contact_info', telegram_id)}\n"
        f"{translate('support.tech_support', telegram_id)}\n"
        f"{translate('support.main_admin', telegram_id)}\n\n"
        f"{translate('support.creator', telegram_id)}\n\n"
        f"{translate('support.ready_to_help', telegram_id)}",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )

@router.message(Command("profile"))
async def profile_handler(message: Message):
    """Обработчик команды профиля | Profile command handler"""
    telegram_id = message.from_user.id
    args = message.text.split()

    #* Если есть аргумент — проверяем права staff | If arg — check staff rights
    if len(args) > 1:
        if not has_role(telegram_id, "staff"):
            await message.answer(translate('warns.no_access', telegram_id))
            return

        #* Ищем игрока по нику или username | Find player by nickname or username
        identifier = args[1].lstrip('@')
        target_user, error = find_user_by_identifier(identifier)
        if not target_user:
            await message.answer(
                translate('profile_view.not_found', telegram_id, nickname=identifier)
            )
            return

        text = build_profile_text(telegram_id, target_id=target_user.telegram_id)
        if not text:
            await message.answer(
                translate('profile_view.not_found', telegram_id, nickname=identifier)
            )
            return

        await message.answer(text, parse_mode="HTML", reply_markup=get_main_keyboard())
        return

    #* Свой профиль | Own profile
    text = build_profile_text(telegram_id)
    if text:
        await message.answer(text, parse_mode="HTML", reply_markup=get_main_keyboard())
    else:
        await message.answer(
            translate('profile.not_found', telegram_id),
            reply_markup=get_start_keyboard()
        )

@router.message(Command("stats"))
async def stats_handler(message: Message):
    """Обработчик команды статистики | Stats command handler"""
    telegram_id = message.from_user.id

    await message.answer(
        f"{translate('stats.title', telegram_id)}\n\n"

        f"{translate('stats.win_rate', telegram_id)}: 58%\n"
        "▰▰▰▰▰▰▰▰▰▰▰▰▰▰▰▰▰▰▱▱▱ 58%\n"
        f"✅ {translate('stats.wins', telegram_id)}: <b>203</b> | ❌ {translate('stats.losses', telegram_id)}: <b>147</b>\n\n"

        f"🏆 <b>{translate('stats.best_map', telegram_id)}:</b> Sandstone\n"
        f"🎯 {translate('stats.win_rate', telegram_id)}: <b>67%</b> | ⚔️ {translate('stats.kd', telegram_id)}: <b>1.8</b>\n\n"

        f"📊 <b>{translate('stats.avg_per_game', telegram_id)}:</b>\n"
        f"🗡️ 18.5 {translate('stats.kills', telegram_id)} | 💀 12.8 {translate('stats.deaths', telegram_id)}\n"
        f"🎯 45.3% {translate('stats.headshots', telegram_id)} | ⚡ 2.3 {translate('stats.kdr', telegram_id)}",
        parse_mode="HTML"
    )

@router.message(Command("top"))
async def top_handler(message: Message):
    """Обработчик команды топа | Top command handler"""
    telegram_id = message.from_user.id

    await message.answer(
        f"{translate('top.title', telegram_id)}\n\n"

        f"🥇 <b>1. GodLike_SO2</b>\n"
        f"   ⭐ {translate('top.elo', telegram_id)}: <b>2450</b> | 📊 {translate('top.win_rate', telegram_id)}: <b>72%</b>\n"
        f"   🎯 2450 {translate('top.kills', telegram_id)} | 🏅 47 {translate('top.mvp', telegram_id)}\n\n"

        f"🥈 <b>2. ProPlayer_Elite</b>\n"
        f"   ⭐ {translate('top.elo', telegram_id)}: <b>2380</b> | 📊 {translate('top.win_rate', telegram_id)}: <b>68%</b>\n"
        f"   🎯 2180 {translate('top.kills', telegram_id)} | 🏅 42 {translate('top.mvp', telegram_id)}\n\n"

        f"🥉 <b>3. KillerInstinct</b>\n"
        f"   ⭐ {translate('top.elo', telegram_id)}: <b>2340</b> | 📊 {translate('top.win_rate', telegram_id)}: <b>65%</b>\n"
        f"   🎯 1950 {translate('top.kills', telegram_id)} | 🏅 38 {translate('top.mvp', telegram_id)}\n\n"

        f"▫️ <b>245. ProPlayer_SO2</b>\n"
        f"   ⭐ {translate('top.elo', telegram_id)}: <b>1850</b> | 📊 {translate('top.win_rate', telegram_id)}: <b>58%</b>\n"
        f"   🎯 1450 {translate('top.kills', telegram_id)} | 🏅 12 {translate('top.mvp', telegram_id)}",
        parse_mode="HTML"
    )

@router.message(Command("history"))
async def history_handler(message: Message):
    """Обработчик команды истории | History command handler"""
    telegram_id = message.from_user.id

    with Session(engine) as session:
        user = session.exec(
            select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
        ).first()

        if not user:
            await message.answer(
                translate('profile.not_found', telegram_id),
                parse_mode="HTML"
            )
            return

        # Сначала пробуем получить матчи из MatchPlayersSchema (с K/D)
        player_matches = session.exec(
            select(MatchPlayersSchema, MatchesSchema)
            .join(MatchesSchema, MatchPlayersSchema.match_id == MatchesSchema.match_id)
            .where(MatchPlayersSchema.user_id == user.user_id)
            .order_by(MatchesSchema.game_created_at.desc())
            .limit(10)
        ).all()

        if player_matches:
            lines = [f"{translate('history.title', telegram_id)}\n"]
            for mp, m in player_matches:
                date_str = m.game_created_at.strftime('%d.%m.%Y %H:%M')
                kd = round(mp.kills / max(mp.deaths, 1), 1)
                lines.append(
                    f"🗺️ <b>{m.map_name}</b> | 📅 {date_str}\n"
                    f"⚔️ {translate('history.kd', telegram_id)}: {kd} | 🎯 {mp.kills}/{mp.deaths}/{mp.assists}\n"
                    f"{'─' * 20}\n"
                )
            await message.answer("".join(lines), parse_mode="HTML")
            return

        # Fallback: ищем через FoundMatchSchema (без K/D)
        all_matches = session.exec(
            select(FoundMatchSchema, MatchesSchema)
            .join(MatchesSchema, FoundMatchSchema.match_id == MatchesSchema.match_id)
            .where(FoundMatchSchema.status == "finished")
            .order_by(MatchesSchema.game_created_at.desc())
            .limit(50)
        ).all()

        user_matches = []
        for fm, m in all_matches:
            try:
                player_ids = json.loads(fm.players)
                if telegram_id in player_ids:
                    user_matches.append((fm, m))
            except (json.JSONDecodeError, TypeError):
                continue
            if len(user_matches) >= 10:
                break

        if not user_matches:
            await message.answer(
                translate('history.empty', telegram_id),
                parse_mode="HTML"
            )
            return

        lines = [f"{translate('history.title', telegram_id)}\n"]
        for fm, m in user_matches:
            date_str = m.game_created_at.strftime('%d.%m.%Y %H:%M')
            lines.append(
                f"🗺️ <b>{m.map_name}</b> | 📅 {date_str}\n"
                f"{'─' * 20}\n"
            )

        await message.answer("".join(lines), parse_mode="HTML")

# Обработчики кнопок | Button handlers
@router.message(F.text.in_(["📊 Профиль", "📊 Profile", "📊 Мой профиль"]))
async def profile_button_handler(message: Message):
    """Обработчик кнопки профиля | Profile button handler"""
    telegram_id = message.from_user.id
    text = build_profile_text(telegram_id)
    if text:
        await message.answer(text, parse_mode="HTML", reply_markup=get_main_keyboard())
    else:
        await message.answer(
            translate('profile.not_found', telegram_id),
            reply_markup=get_start_keyboard()
        )

@router.message(F.text.in_(["🎮 Найти лобби", "🎮 Find lobby"]))
async def lobby_button_handler(message: Message):
    """Обработчик кнопки поиска лобби | Lobby search button handler"""
    await lobby_handler(message)

@router.message(F.text.in_(["📈 Статистика", "📈 Stats"]))
async def stats_button_handler(message: Message):
    """Обработчик кнопки статистики | Stats button handler"""
    await stats_handler(message)

@router.message(F.text.in_(["🏆 Рейтинг", "🏆 Rating", "🏆 Raiting"]))
async def top_button_handler(message: Message):
    """Обработчик кнопки рейтинга | Top button handler"""
    await top_handler(message)

@router.message(F.text.in_(["📅 История", "📅 History"]))
async def history_button_handler(message: Message):
    """Обработчик кнопки истории | History button handler"""
    await history_handler(message)

@router.message(F.text.in_(["❓ Помощь", "❓ Help"]))
async def help_button_handler(message: Message):
    """Обработчик кнопки помощи | Help button handler"""
    await support_button_handler(message)

@router.message(F.text.in_(["📞 Поддержка", "📞 Support"]))
async def support_btn_handler(message: Message):
    """Обработчик кнопки поддержка | Support button handler"""
    await support_button_handler(message)

@router.message(F.text.in_(["🚀 Начать регистрацию", "🚀 Start registration"]))
async def register_btn_handler(message: Message, state: FSMContext):
    """Обработчик кнопки регистрации | Register button handler"""
    from app.handlers.players.start import command_register_handler
    await command_register_handler(message, state)
