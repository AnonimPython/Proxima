# Clan menu and overview.
# The main clan screen, clan info and the member list live here.
#
# Меню и обзор клана.
# Главный экран клана, информация и список участников лежат здесь.

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlmodel import Session, select

from app.database.clans import get_clan_members_count, get_user_clan
from app.database.users import get_user_db_id
from app.database.models import ClanMembersSchema, engine
from app.localization import translate

from .keyboards import build_main_keyboard
from .service import (
    build_clan_text,
    get_clan_owner_nickname,
    get_player_nickname,
)

router = Router(name="clans.menu")


async def send_clan_menu(message: Message, telegram_id: int | None = None):
    telegram_id = telegram_id or message.from_user.id
    user_id = get_user_db_id(telegram_id)

    if not user_id:
        await message.answer("❌ Сначала зарегистрируйтесь через /register")
        return

    clan, membership = get_user_clan(user_id)
    is_owner = membership.role == "owner" if membership else False

    text = translate("clans.menu", telegram_id)
    if clan:
        text = build_clan_text(telegram_id, clan, membership)

    await message.answer(
        text,
        reply_markup=build_main_keyboard(bool(clan), is_owner),
        parse_mode="HTML",
    )


@router.message(Command("clan"))
async def clan_command(message: Message):
    await send_clan_menu(message)


@router.callback_query(F.data == "clan_info")
async def clan_info_handler(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    if not user_id:
        await callback.answer("❌ Ошибка")
        return

    clan, membership = get_user_clan(user_id)
    if not clan:
        await callback.answer(translate("clans.no_clan", telegram_id))
        return

    owner_nickname = get_clan_owner_nickname(clan)
    count = get_clan_members_count(clan.clan_id)
    date = clan.created_at.strftime("%d.%m.%Y")

    text = translate(
        "clans.info",
        telegram_id,
        name=clan.name,
        tag=clan.tag,
        owner=owner_nickname,
        count=count,
        date=date,
    )
    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "clan_members")
async def clan_members_handler(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    if not user_id:
        await callback.answer("❌ Ошибка")
        return

    clan, membership = get_user_clan(user_id)
    if not clan:
        await callback.answer(translate("clans.no_clan", telegram_id))
        return

    with Session(engine) as session:
        members = session.exec(
            select(ClanMembersSchema)
            .where(ClanMembersSchema.clan_id == clan.clan_id)
            .order_by(ClanMembersSchema.joined_at.asc())
        ).all()

    text = translate("clans.members", telegram_id, name=clan.name, tag=clan.tag)

    for member in members:
        nickname = get_player_nickname(member.user_id)
        role_icon = (
            translate("clans.role_owner")
            if member.role == "owner"
            else translate("clans.role_member")
        )
        date = member.joined_at.strftime("%d.%m.%Y")
        text += translate(
            "clans.member_entry",
            telegram_id,
            role=role_icon,
            nickname=nickname,
            date=date,
        )

    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.answer()
