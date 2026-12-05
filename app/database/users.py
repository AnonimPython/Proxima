# User and game-profile database reads.
# This file only contains simple SELECT queries.
#
# Чтение пользователей и игровых профилей из базы.
# Здесь только простые SELECT-запросы.

from sqlmodel import Session, select

from app.database.models import GameProfilesSchema, UsersSchema, engine


def get_user_by_telegram_id(telegram_id: int) -> UsersSchema | None:
    """Find a user by Telegram ID. Returns UsersSchema or None.

    Находит пользователя по Telegram ID. Возвращает UsersSchema или None.
    """
    with Session(engine) as session:
        statement = select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
        return session.exec(statement).first()


def get_user_db_id(telegram_id: int) -> int | None:
    """Find the internal user ID by Telegram ID. Returns int or None.

    Находит внутренний ID пользователя по Telegram ID. Возвращает int или None.
    """
    user = get_user_by_telegram_id(telegram_id)
    return user.user_id if user else None


def get_game_profile(user_id: int) -> GameProfilesSchema | None:
    """Find a game profile by internal user ID. Returns GameProfilesSchema or None.

    Находит игровой профиль по внутреннему ID пользователя. Возвращает GameProfilesSchema или None.
    """
    with Session(engine) as session:
        statement = select(GameProfilesSchema).where(GameProfilesSchema.user_id == user_id)
        return session.exec(statement).first()


def get_nickname(user_id: int, default: str = "Unknown") -> str:
    """Find a player nickname by internal user ID. Returns str.

    Находит ник игрока по внутреннему ID пользователя. Возвращает str.
    """
    profile = get_game_profile(user_id)
    return profile.nickname if profile else default
