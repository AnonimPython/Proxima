# Clan database reads.
# This file only contains simple SELECT queries.
#
# Чтение кланов из базы.
# Здесь только простые SELECT-запросы.

from sqlmodel import Session, select

from app.database.models import ClanMembersSchema, ClansSchema, engine


def get_user_clan(user_id: int) -> tuple[ClansSchema | None, ClanMembersSchema | None]:
    """Find a user's clan and membership. Returns (clan, membership) or (None, None).

    Находит клан и участие пользователя. Возвращает (clan, membership) или (None, None).
    """
    with Session(engine) as session:
        membership = session.exec(
            select(ClanMembersSchema).where(ClanMembersSchema.user_id == user_id)
        ).first()
        if not membership:
            return None, None

        clan = session.exec(
            select(ClansSchema).where(ClansSchema.clan_id == membership.clan_id)
        ).first()
        return clan, membership


def get_clan_members_count(clan_id: int) -> int:
    """Count clan members. Returns int.

    Считает участников клана. Возвращает int.
    """
    with Session(engine) as session:
        members = session.exec(
            select(ClanMembersSchema).where(ClanMembersSchema.clan_id == clan_id)
        ).all()
        return len(members)
