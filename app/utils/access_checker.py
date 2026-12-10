'''
ACCESS CHECKER FOR STAFF COMMANDS | ПРОВЕРКА ДОСТУПА ДЛЯ STAFF КОМАНД
'''

#* Role hierarchy | Иерархия ролей:
#* creator > admin > staff > match_checker > player

from sqlmodel import Session, select
from app.database.models import engine, UsersSchema

ROLE_HIERARCHY = {
    "creator": 5,
    "admin": 4,
    "staff": 3,
    "match_checker": 2,
    "player": 1,
}

def has_role(user_id: int, required_role: str) -> bool:
    """Проверяет, имеет ли пользователь роль не ниже required_role"""
    with Session(engine) as session:
        user_stmt = select(UsersSchema).where(UsersSchema.telegram_id == user_id)
        user = session.exec(user_stmt).first()
        if not user:
            return False
        user_level = ROLE_HIERARCHY.get(user.role, 0)
        required_level = ROLE_HIERARCHY.get(required_role, 0)
        return user_level >= required_level

def is_creator(user_id: int) -> bool:
    """Проверяет, является ли пользователь создателем | Check if user is creator"""
    with Session(engine) as session:
        user_stmt = select(UsersSchema).where(UsersSchema.telegram_id == user_id)
        user = session.exec(user_stmt).first()
        return user and user.role == "creator"

def is_admin(user_id: int) -> bool:
    """Проверяет, является ли пользователь админом или выше | Check if user is admin+"""
    return has_role(user_id, "admin")

def is_staff(user_id: int) -> bool:
    """Проверяет, является ли пользователь staff или выше | Check if user is staff+"""
    return has_role(user_id, "staff")

def is_moderator(user_id: int) -> bool:
    """Алиас для is_staff (старое название) | Alias for is_staff (old name)"""
    return has_role(user_id, "staff")

def is_match_checker(user_id: int) -> bool:
    """Проверяет, может ли проверять матчи | Check if user can check matches"""
    return has_role(user_id, "match_checker")

def can_manage_roles(executor_id: int, target_role: str) -> bool:
    """Проверяет, может ли исполнитель назначать роль | Check if executor can assign role"""
    with Session(engine) as session:
        user_stmt = select(UsersSchema).where(UsersSchema.telegram_id == executor_id)
        executor = session.exec(user_stmt).first()
        if not executor:
            return False

        # Создатель может назначать любые роли | Creator can assign any role
        if executor.role == "creator":
            return True

        # Админ может назначать staff, match_checker (но не admin или creator)
        if executor.role == "admin":
            return target_role in ["staff", "match_checker"]

        return False

def can_ban_user(executor_id: int, target_user) -> bool:
    """Проверяет, может ли исполнитель забанить игрока | Check if executor can ban target"""
    if executor_id == target_user.telegram_id:
        return False

    with Session(engine) as session:
        executor_stmt = select(UsersSchema).where(UsersSchema.telegram_id == executor_id)
        executor = session.exec(executor_stmt).first()

        if not executor:
            return False

        executor_level = ROLE_HIERARCHY.get(executor.role, 0)
        target_level = ROLE_HIERARCHY.get(target_user.role, 0)

        # Можно банить только тех, кто ниже по иерархии | Can only ban lower roles
        return executor_level > target_level

def find_user_by_identifier(identifier: str):
    """Находит пользователя по username, nickname или Telegram ID | Find user by identifier.
    Identity source of truth is telegram_id (immutable). Username is only a lookup alias.
    """
    with Session(engine) as session:
        raw = (identifier or "").strip()
        if raw.lower().startswith("id:"):
            raw = raw[3:].strip()

        if raw.isdigit():
            telegram_id = int(raw)
            user_stmt = select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
            user = session.exec(user_stmt).first()
            if not user:
                # Пробуем найти по game_id | Try to find by game_id
                from app.database.models import GameProfilesSchema
                profile = session.exec(
                    select(GameProfilesSchema).where(GameProfilesSchema.game_id == raw)
                ).first()
                if profile:
                    user = session.exec(
                        select(UsersSchema).where(UsersSchema.user_id == profile.user_id)
                    ).first()
            if not user:
                return None, f"❌ Пользователь с Telegram ID {raw} не найден"
            return user, ""

        username = raw.replace('@', '').strip()

        user_stmt = select(UsersSchema).where(UsersSchema.username == username)
        user = session.exec(user_stmt).first()

        if not user:
            # Пробуем найти по никнейму | Try to find by nickname
            from app.database.models import GameProfilesSchema
            profile = session.exec(
                select(GameProfilesSchema).where(GameProfilesSchema.nickname == username)
            ).first()
            if profile:
                user = session.exec(
                    select(UsersSchema).where(UsersSchema.user_id == profile.user_id)
                ).first()

        if not user:
            return None, f"❌ Пользователь @{username} не найден"

        return user, ""