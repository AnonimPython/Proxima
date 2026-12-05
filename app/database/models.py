from sqlmodel import Field, Session, SQLModel, create_engine, select
from typing import Optional, List, Any
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from sqlalchemy import BigInteger, text

moscow_tz = ZoneInfo("Europe/Moscow")


class UsersSchema(SQLModel, table=True):
    __tablename__ = "users"

    user_id: Optional[int] = Field(default=None, primary_key=True)
    telegram_id: int = Field(sa_type=BigInteger, unique=True, index=True, nullable=False)
    username: Optional[str] = Field(default=None)
    first_name: str = Field(nullable=False)
    last_name: Optional[str] = Field(default=None)
    phone_number: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz))
    is_banned: bool = Field(default=False)
    ban_reason: Optional[str] = Field(default=None)
    role: str = Field(default="player")
    league: str = Field(default="free")  # free | pro | legend

class GameProfilesSchema(SQLModel, table=True):
    __tablename__ = "game_profiles"

    game_profile_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.user_id", nullable=False)
    nickname: str = Field(nullable=False, max_length=16, unique=True)
    game_id: str = Field(nullable=False, unique=True, min_length=8)
    level: int = Field(default=1)
    experience: int = Field(default=0)
    league: str = Field(default="free")  #* free | pro | legend
    join_date: datetime = Field(default_factory=lambda: datetime.now(moscow_tz))
    total_games: int = Field(default=0)
    
class WarnsSchema(SQLModel, table=True):
    __tablename__ = "warns"

    warn_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.user_id", nullable=False)
    warned_by: int = Field(foreign_key="users.user_id", nullable=False)
    reason: str = Field(nullable=False)
    warned_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz))
    expires_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz) + timedelta(days=7))
    is_active: bool = Field(default=True)

class UserStatsSchema(SQLModel, table=True):
    __tablename__ = "user_statistics"

    stats_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.user_id", nullable=False)
    profile_id: int = Field(foreign_key="game_profiles.game_profile_id", nullable=False)
    kills: int = Field(default=0)
    deaths: int = Field(default=0)
    kd_ratio: float = Field(default=0.0)
    wins: int = Field(default=0)
    losses: int = Field(default=0)
    win_rate: float = Field(default=0.0)
    avg_score: float = Field(default=0.0)
    fpr: float = Field(default=0.0)
    assists: int = Field(default=0)
    rating: int = Field(default=0)

class MatchPlayersSchema(SQLModel, table=True):
    __tablename__ = "match_players"
    
    match_player_id: Optional[int] = Field(
        default=None, primary_key=True,
    )
    match_id: int = Field(foreign_key="matches.match_id", nullable=False)
    user_id: int = Field(foreign_key="users.user_id", nullable=False)
    kills: int = Field(default=0)
    deaths: int = Field(default=0)
    assists: int = Field(default=0)

class MatchesSchema(SQLModel, table=True):
    __tablename__ = "matches"
    
    match_id: Optional[int] = Field(
        default=None, primary_key=True
    )
    map_name: str = Field(nullable=False)
    status: str = Field(default="created")
    game_created_at: datetime = Field(
        default_factory=lambda: datetime.now(moscow_tz)
    )
    finished_at: Optional[datetime] = Field(default=None)
    lobby_id: Optional[int] = Field(foreign_key="found_match.lobby_id", default=None)

class FoundMatchSchema(SQLModel, table=True):
    __tablename__ = "found_match"

    lobby_id: Optional[int] = Field(default=None, primary_key=True)
    players: str = Field(default="[]")
    max_players: int = Field(default=10)
    current_players: int = Field(default=0)
    status: str = Field(default="waiting")  #? waiting|full|started|finished
    created_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz))
    game_started_at: Optional[datetime] = Field(default=None)
    match_id: Optional[int] = Field(foreign_key="matches.match_id", default=None)

    def is_full(self) -> bool:
        """Проверить, заполнено ли лобби | Check if lobby is full"""
        return self.current_players >= self.max_players

class ClansSchema(SQLModel, table=True):
    __tablename__ = "clans"

    clan_id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True, nullable=False, max_length=32)
    tag: str = Field(nullable=False, max_length=6)
    owner_id: int = Field(foreign_key="users.user_id", nullable=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz))
    members_count: int = Field(default=1)

class ClanMembersSchema(SQLModel, table=True):
    __tablename__ = "clan_members"

    member_id: Optional[int] = Field(default=None, primary_key=True)
    clan_id: int = Field(foreign_key="clans.clan_id", nullable=False)
    user_id: int = Field(foreign_key="users.user_id", nullable=False)
    role: str = Field(default="member")  # owner | member
    joined_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz))

class UserBansSchema(SQLModel, table=True):
    __tablename__ = "user_bans"
    
    ban_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.user_id", nullable=False)
    banned_by: int = Field(foreign_key="users.user_id", nullable=False)  # Кто забанил | Who ban
    ban_type: str = Field(default="admin_mute")  # admin_mute, lobby_leave, etc
    reason: str = Field(default="Не указана")
    duration_minutes: int = Field(default=60)  # Длительность в минутах | Time in minutes
    banned_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz))
    unbanned_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz) + timedelta(minutes=60))
    is_active: bool = Field(default=True)
    unbanned_by: Optional[int] = Field(foreign_key="users.user_id", default=None)  # Кто разбанил | Who unban
    unbanned_at_time: Optional[datetime] = Field(default=None)  # Когда разбанен | When take unban

class MatchPhotosSchema(SQLModel, table=True):
    __tablename__ = "match_photos"
    
    photo_id: Optional[int] = Field(default=None, primary_key=True)
    match_id: int = Field(foreign_key="matches.match_id", nullable=False)
    user_id: int = Field(foreign_key="users.user_id", nullable=False)
    photo_path: str = Field(nullable=False)  # Путь к файлу фото | path to photo
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz))
    status: str = Field(default="pending")  # pending, approved, rejected
    
class ReportsSchema(SQLModel, table=True):
    '''Жалобы на игроков | Player reports'''
    __tablename__ = "reports"

    report_id: Optional[int] = Field(default=None, primary_key=True)
    reporter_id: int = Field(foreign_key="users.user_id", nullable=False)
    reporter_username: Optional[str] = Field(default=None)
    accused_identifier: str = Field(nullable=False)
    reason: str = Field(nullable=False)
    status: str = Field(default="pending")  # pending | accepted | rejected
    accepted_by: Optional[int] = Field(default=None, foreign_key="users.user_id")
    report_chat_message_id: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz))

class ActionLogsSchema(SQLModel, table=True):
    '''Действия пользователей | User actions'''
    __tablename__ = "action_logs"

    log_id: Optional[int] = Field(default=None, primary_key=True)
    telegram_id: int = Field(sa_type=BigInteger, index=True, nullable=False)
    username: Optional[str] = Field(default=None)
    action_type: str = Field(index=True, nullable=False)  # command | message | callback
    details: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(moscow_tz), index=True)

#* Создание БД (PostgreSQL) | Create database (PostgreSQL)
from app.config import config as app_config
from app.logger import server_logger

engine = create_engine(app_config.DATABASE_URL, echo=False)

#* Создаём таблицы при старте (с retry) | Create tables on startup (with retry)
import time

MAX_RETRIES = 5
for attempt in range(1, MAX_RETRIES + 1):
    try:
        SQLModel.metadata.create_all(engine)
        server_logger.info("✅ Database tables created | Таблицы БД созданы")

        #* Миграция: telegram_id → BIGINT | Migration: telegram_id → BIGINT
        try:
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE users ALTER COLUMN telegram_id TYPE BIGINT;"))
                conn.commit()
            server_logger.info("✅ Migration: telegram_id → BIGINT")
        except Exception:
            pass

        break
    except Exception as e:
        if attempt < MAX_RETRIES:
            server_logger.warning(f"⏳ DB not ready (attempt {attempt}/{MAX_RETRIES}): {e}")
            time.sleep(3)
        else:
            server_logger.error(f"❌ Failed to create tables: {e}")
            raise