# Lobby ban checks.
# Lobby exits and manual bans use the same records here.
#
# Проверка банов лобби.
# Выходы из лобби и ручные баны работают через одни и те же записи.

from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.database.users import get_user_db_id
from app.database.models import UserBansSchema, engine, moscow_tz
from app.logger import moderation_logger


def is_user_banned(telegram_id: int) -> bool:
    try:
        user_id = get_user_db_id(telegram_id)
        if not user_id:
            return False

        with Session(engine) as session:
            statement = select(UserBansSchema).where(
                UserBansSchema.user_id == user_id,
                UserBansSchema.is_active == True,
            )
            active_ban = session.exec(statement).first()

            if active_ban and active_ban.unbanned_at.replace(tzinfo=moscow_tz) > datetime.now(moscow_tz):
                return True
            return False
    except Exception as error:
        moderation_logger.error(f"Ошибка проверки бана: {error}")
        return False


def ban_user(
    telegram_id: int,
    ban_type: str = "lobby_leave",
    reason: str = "Выход из заполненного лобби",
    minutes: int = 1,
):
    user_id = get_user_db_id(telegram_id)
    if not user_id:
        return

    with Session(engine) as session:
        new_ban = UserBansSchema(
            user_id=user_id,
            banned_by=user_id,
            ban_type=ban_type,
            reason=reason,
            duration_minutes=minutes,
            unbanned_at=datetime.now(moscow_tz) + timedelta(minutes=minutes),
        )
        session.add(new_ban)
        session.commit()

    moderation_logger.info(
        f"Выдан бан: user_id={user_id}, type={ban_type}, minutes={minutes}, reason={reason}"
    )
