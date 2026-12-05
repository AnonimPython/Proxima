# Clan display helpers.
# Database reads live in app.database.clans; this file builds clan texts.
#
# Помощники для отображения кланов.
# Чтение из базы лежит в app.database.clans, здесь собираются тексты клана.

from app.database.clans import get_clan_members_count, get_user_clan
from app.database.models import ClanMembersSchema, ClansSchema
from app.database.users import get_nickname, get_user_db_id
from app.localization import translate


def get_clan_owner_nickname(clan: ClansSchema) -> str:
    """Return the clan owner's nickname. Returns str.

    Возвращает ник владельца клана. Возвращает str.
    """
    return get_nickname(clan.owner_id)


def get_player_nickname(user_id: int) -> str:
    """Return a player's nickname. Returns str.

    Возвращает ник игрока. Возвращает str.
    """
    return get_nickname(user_id)


def build_clan_text(
    telegram_id: int,
    clan: ClansSchema,
    membership: ClanMembersSchema,
) -> str:
    """Build the main clan info text. Returns str.

    Собирает основной текст информации о клане. Возвращает str.
    """
    role = "👑 Owner" if membership.role == "owner" else "👤 Member"
    count = get_clan_members_count(clan.clan_id)
    return translate(
        "clans.user_clan_info",
        telegram_id,
        name=clan.name,
        tag=clan.tag,
        role=role,
        count=count,
    )


def build_clan_menu(
    telegram_id: int,
) -> tuple[str | None, tuple[ClansSchema, ClanMembersSchema] | None]:
    """Build clan menu text and data. Returns (text, (clan, membership)) or (None, None).

    Собирает текст меню клана и данные. Возвращает (text, (clan, membership)) или (None, None).
    """
    user_id = get_user_db_id(telegram_id)
    if not user_id:
        return None, None

    clan, membership = get_user_clan(user_id)
    if not clan or not membership:
        return translate("clans.no_clan", telegram_id), None

    return build_clan_text(telegram_id, clan, membership), (clan, membership)
