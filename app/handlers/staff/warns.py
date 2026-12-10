'''
WARN SYSTEM | СИСТЕМА ВАРНОВ
'''

#* Regular libs | Постоянные библиотеки
from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import Command
from datetime import datetime, timedelta
from sqlmodel import Session, select
from zoneinfo import ZoneInfo

#* Internal libraries | Внутренние библиотеки проекта
from app.database.models import engine, UsersSchema, GameProfilesSchema, WarnsSchema, UserBansSchema
from app.localization import translate
from app.logger import moderation_logger
from app.utils.access_checker import is_admin, is_staff, find_user_by_identifier, can_ban_user
# from app.utils.rich_tables import send_table, tg_username

router = Router()
moscow_tz = ZoneInfo("Europe/Moscow")

#* Лимиты варнов по лигам | Warn limits by league
LEAGUE_LIMITS = {
    "free": 3,
    "pro": 7,
    "legend": 12,
}

def get_league_limit(league: str) -> int:
    """Возвращает лимит варнов для лиги | Get warn limit for league"""
    return LEAGUE_LIMITS.get(league, 3)

def get_player_nickname(user_id: int) -> str:
    """Получает ник игрока по user_id | Get nickname by user_id"""
    with Session(engine) as session:
        profile = session.exec(
            select(GameProfilesSchema).where(GameProfilesSchema.user_id == user_id)
        ).first()
        return profile.nickname if profile else "Unknown"

def auto_ban_for_warn_limit(user_id: int, nickname: str, league: str):
    """Автоматический бан при достижении лимита варнов | Auto-ban on warn limit"""
    limit = get_league_limit(league)
    now = datetime.now(moscow_tz)
    unban_time = now + timedelta(hours=6)

    with Session(engine) as session:
        user = session.exec(select(UsersSchema).where(UsersSchema.user_id == user_id)).first()
        if user:
            new_ban = UserBansSchema(
                user_id=user.user_id,
                banned_by=user.user_id,
                ban_type="warn_limit",
                reason=f"Достигнут лимит варнов ({limit}) для лиги {league}",
                duration_minutes=360,
                banned_at=now,
                unbanned_at=unban_time,
                is_active=True
            )
            session.add(new_ban)
            session.commit()

    moderation_logger.warning(
        f"Автобан за лимит варнов: user_id={user_id}, nickname={nickname}, league={league}, until={unban_time:%d.%m.%Y %H:%M}"
    )
    return unban_time

@router.message(Command("warn"))
async def warn_command(message: Message):
    """Выдать предупреждение игроку | Issue a warning to a player"""
    telegram_id = message.from_user.id

    #* Только admin+ могут выдавать варны | Only admin+ can warn
    if not is_admin(telegram_id):
        await message.answer(translate('warns.no_access', telegram_id))
        return

    parts = message.text.split()
    if len(parts) < 3:
        await message.answer(translate('warns.wrong_format', telegram_id), parse_mode="HTML")
        return

    identifier = parts[1]
    reason = ' '.join(parts[2:])

    user, error = find_user_by_identifier(identifier)
    if error:
        await message.answer(error)
        return

    #* Проверяем, может ли админ варнить этого пользователя | Check if can warn target
    if not can_ban_user(telegram_id, user):
        await message.answer(translate('warns.not_found', telegram_id))
        return

    nickname = get_player_nickname(user.user_id)
    now = datetime.now(moscow_tz)
    expires = now + timedelta(days=7)

    #* Создаём варн | Create warn
    with Session(engine) as session:
        staff = session.exec(select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)).first()
        warn = WarnsSchema(
            user_id=user.user_id,
            warned_by=staff.user_id if staff else user.user_id,
            reason=reason,
            warned_at=now,
            expires_at=expires,
            is_active=True
        )
        session.add(warn)
        session.commit()

        #* Считаем активные варны | Count active warns
        count = session.exec(
            select(WarnsSchema).where(
                WarnsSchema.user_id == user.user_id,
                WarnsSchema.is_active == True,
                WarnsSchema.expires_at > now
            )
        ).all()
        warn_count = len(count)

    #* Уведомление админу | Notification to admin
    staff_username = message.from_user.username or "Admin"
    moderation_logger.info(
        f"Варн: @{staff_username} -> {nickname} ({user.telegram_id}), причина: {reason}, всего активных: {warn_count}"
    )
    await message.answer(
        translate('warns.warned', telegram_id, nickname=nickname, reason=reason, staff=staff_username, count=warn_count),
        parse_mode="HTML"
    )

    #* Уведомление игроку в ЛС | Notification to player
    try:
        await message.bot.send_message(
            chat_id=user.telegram_id,
            text=translate('warns.user_message', user.telegram_id, reason=reason),
            parse_mode="HTML"
        )
    except:
        pass

    #* Проверка лимита варнов по лиге | Check warn limit by league
    limit = get_league_limit(user.league)
    if warn_count >= limit:
        unban_time = auto_ban_for_warn_limit(user.user_id, nickname, user.league)
        unban_str = unban_time.strftime('%d.%m.%Y %H:%M')

        #* Уведомление админу об авто-бане | Notify admin about auto-ban
        await message.answer(
            translate('warns.league_ban', telegram_id, nickname=nickname, limit=limit, league=user.league.upper(), unban=unban_str),
            parse_mode="HTML"
        )

        #* Уведомление игроку об авто-бане | Notify player about auto-ban
        try:
            await message.bot.send_message(
                chat_id=user.telegram_id,
                text=(
                    f"🔴 <b>АВТОБАН НА 6 ЧАСОВ</b>\n\n"
                    f"⚠️ Достигнут лимит предупреждений ({limit})\n"
                    f"🏆 Лига: {user.league.upper()}\n"
                    f"🕒 Разбан: {unban_str}\n\n"
                    f"По вопросам обращайтесь к администрации"
                ),
                parse_mode="HTML"
            )
        except:
            pass

@router.message(Command("unwarn"))
async def unwarn_command(message: Message):
    """Снять предупреждение | Remove a warning"""
    telegram_id = message.from_user.id

    if not is_admin(telegram_id):
        await message.answer(translate('warns.no_access', telegram_id))
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.answer(translate('warns.unwarn_wrong_format', telegram_id), parse_mode="HTML")
        return

    identifier = parts[1]
    user, error = find_user_by_identifier(identifier)
    if error:
        await message.answer(error)
        return

    nickname = get_player_nickname(user.user_id)
    now = datetime.now(moscow_tz)

    #* Снимаем самый старый активный варн | Remove oldest active warn
    with Session(engine) as session:
        active_warn = session.exec(
            select(WarnsSchema).where(
                WarnsSchema.user_id == user.user_id,
                WarnsSchema.is_active == True,
                WarnsSchema.expires_at > now
            ).order_by(WarnsSchema.warned_at.asc())
        ).first()

        if not active_warn:
            await message.answer(
                translate('warns.unwarn_not_found', telegram_id, nickname=nickname),
                parse_mode="HTML"
            )
            return

        active_warn.is_active = False
        session.commit()

    staff_username = message.from_user.username or "Admin"
    moderation_logger.info(
        f"Снят варн: @{staff_username} -> {nickname} ({user.telegram_id})"
    )
    await message.answer(
        translate('warns.unwarn_success', telegram_id, nickname=nickname, staff=staff_username),
        parse_mode="HTML"
    )

@router.message(Command("warns"))
async def warns_info_command(message: Message):
    """Показать историю варнов (с причинами только для staff) | Show warn history"""
    telegram_id = message.from_user.id

    parts = message.text.split()
    if len(parts) < 2:
        await message.answer(translate('warns.info_wrong_format', telegram_id), parse_mode="HTML")
        return

    identifier = parts[1]
    user, error = find_user_by_identifier(identifier)
    if error:
        await message.answer(error)
        return

    is_staff_user = is_staff(telegram_id)
    nickname = get_player_nickname(user.user_id)
    now = datetime.now(moscow_tz)

    with Session(engine) as session:
        warns = session.exec(
            select(WarnsSchema).where(WarnsSchema.user_id == user.user_id)
            .order_by(WarnsSchema.warned_at.desc())
        ).all()

    if not warns:
        await message.answer(
            translate('warns.info_empty', telegram_id, nickname=nickname),
            parse_mode="HTML"
        )
        return

    # rows = []
    # for warn in warns[:15]:
    #     status = "активен / active" if (warn.is_active and warn.expires_at > now) else "истёк / expired"
    #     warned_date = warn.warned_at.strftime('%d.%m.%Y %H:%M')
    #     expires = warn.expires_at.strftime('%d.%m.%Y %H:%M') if warn.expires_at else "-"
    #     if is_staff_user:
    #         with Session(engine) as session:
    #             warner = session.exec(select(UsersSchema).where(UsersSchema.user_id == warn.warned_by)).first()
    #             staff_name = tg_username(warner) if warner else "Unknown"
    #         rows.append([warned_date, status, warn.reason, staff_name, expires])
    #     else:
    #         rows.append([warned_date, status, expires])
    # headers = ["Дата / Date", "Статус / Status", "Причина / Reason", "Кто выдал / By", "Истекает / Expires"] if is_staff_user else ["Дата / Date", "Статус / Status", "Истекает / Expires"]
    # await send_table(message, f"История варнов / Warn history: {nickname} ({tg_username(user)}, id:{user.telegram_id})", headers, rows)

    text = translate('warns.info_title', telegram_id, nickname=nickname)

    for i, warn in enumerate(warns[:10], 1):
        if warn.is_active and warn.expires_at > now:
            status = translate('warns.info_active', telegram_id)
        else:
            status = translate('warns.info_expired', telegram_id)

        warned_date = warn.warned_at.strftime('%d.%m.%Y %H:%M')

        #* Причину видит только staff и выше | Only staff and above can see the reason.
        if is_staff_user:
            #* Кто выдал | Who issued
            with Session(engine) as session:
                warner = session.exec(
                    select(UsersSchema).where(UsersSchema.user_id == warn.warned_by)
                ).first()
                staff_name = warner.username if warner else "Unknown"
            text += translate('warns.info_entry', telegram_id, num=i, reason=warn.reason, staff=staff_name, date=warned_date, status=status)
        else:
            text += f"⚠️ Варн #{i}\n📅 {warned_date} | {status}\n\n"

    await message.answer(text, parse_mode="HTML")
