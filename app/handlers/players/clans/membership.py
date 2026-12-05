# Clan membership actions.
# Leaving, disbanding and kicking members are handled together.
#
# Действия с составом клана.
# Выход, расформирование и исключение участников лежат рядом.

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlmodel import Session, select

from app.database.clans import get_clan_members_count, get_user_clan
from app.database.users import get_user_db_id
from app.database.models import ClanMembersSchema, ClansSchema, engine
from app.localization import translate
from app.logger import clan_logger
from app.utils.access_checker import find_user_by_identifier

from .keyboards import build_disband_confirm_keyboard, build_leave_confirm_keyboard
from .menu import send_clan_menu
from .service import get_player_nickname
from .states import CLAN_KICK_WAITING

router = Router(name="clans.membership")


@router.callback_query(F.data == "clan_leave")
async def clan_leave_confirm(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan:
        await callback.answer(translate("clans.no_clan", telegram_id))
        return

    if membership.role == "owner":
        await callback.answer(translate("clans.leave_owner_forbidden", telegram_id))
        return

    await callback.message.edit_text(
        translate("clans.leave_confirm", telegram_id),
        reply_markup=build_leave_confirm_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "clan_leave_yes")
async def clan_leave_execute(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan or membership.role == "owner":
        await callback.answer(translate("clans.leave_owner_forbidden", telegram_id))
        return

    with Session(engine) as session:
        membership = session.exec(
            select(ClanMembersSchema).where(ClanMembersSchema.user_id == user_id)
        ).first()
        clan = session.exec(
            select(ClansSchema).where(ClansSchema.clan_id == clan.clan_id)
        ).first()
        if membership and clan:
            session.delete(membership)
            clan.members_count = get_clan_members_count(clan.clan_id) - 1
        session.commit()

    clan_logger.info(f"Выход из клана: user_id={user_id}")
    await callback.message.edit_text(
        translate("clans.leave_success", telegram_id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "clan_leave_no")
async def clan_leave_cancel(callback: CallbackQuery):
    await send_clan_menu(callback.message, callback.from_user.id)
    await callback.answer()


@router.callback_query(F.data == "clan_disband_confirm")
async def clan_disband_confirm(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan or membership.role != "owner":
        await callback.answer(translate("clans.no_permission", telegram_id))
        return

    await callback.message.edit_text(
        translate("clans.disband_confirm", telegram_id),
        reply_markup=build_disband_confirm_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "clan_disband_yes")
async def clan_disband_execute(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan or membership.role != "owner":
        await callback.answer(translate("clans.no_permission", telegram_id))
        return

    with Session(engine) as session:
        clan = session.exec(
            select(ClansSchema).where(ClansSchema.clan_id == clan.clan_id)
        ).first()
        if not clan:
            await callback.answer(translate("clans.no_clan", telegram_id))
            return

        members = session.exec(
            select(ClanMembersSchema).where(ClanMembersSchema.clan_id == clan.clan_id)
        ).all()
        for member in members:
            session.delete(member)
        session.delete(clan)
        session.commit()

    clan_logger.info(f"Клан расформирован: telegram_id={telegram_id}")
    await callback.message.edit_text(
        translate("clans.disband_success", telegram_id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "clan_kick")
async def clan_kick_start(callback: CallbackQuery, state: FSMContext):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan or membership.role != "owner":
        await callback.answer(translate("clans.no_permission", telegram_id))
        return

    await callback.message.edit_text(
        "🔴 <b>Исключение из клана</b>\n\n"
        "Введите <b>username</b> игрока для исключения:\n\n"
        "Пример: <code>@username</code>",
        parse_mode="HTML",
    )
    await state.set_state(CLAN_KICK_WAITING)
    await callback.answer()


@router.message(StateFilter(CLAN_KICK_WAITING), F.text)
async def clan_kick_process(message: Message, state: FSMContext):
    telegram_id = message.from_user.id
    identifier = message.text.strip()

    target_user, error = find_user_by_identifier(identifier)

    if error:
        await message.answer(translate("clans.kick_not_in_clan", telegram_id))
        return

    user_id = get_user_db_id(telegram_id)
    clan, membership = get_user_clan(user_id)

    if not clan or membership.role != "owner":
        await message.answer(translate("clans.no_permission", telegram_id))
        await state.clear()
        return

    target_clan, target_membership = get_user_clan(target_user.user_id)
    if not target_clan or target_clan.clan_id != clan.clan_id:
        await message.answer(translate("clans.kick_not_in_clan", telegram_id))
        await state.clear()
        return

    if target_membership.role == "owner":
        await message.answer(translate("clans.kick_not_owner", telegram_id))
        await state.clear()
        return

    clan_id = clan.clan_id
    clan_name = clan.name
    clan_tag = clan.tag

    with Session(engine) as session:
        target_membership = session.exec(
            select(ClanMembersSchema).where(
                ClanMembersSchema.user_id == target_user.user_id,
                ClanMembersSchema.clan_id == clan_id,
            )
        ).first()
        db_clan = session.exec(
            select(ClansSchema).where(ClansSchema.clan_id == clan_id)
        ).first()
        if target_membership and db_clan:
            session.delete(target_membership)
            db_clan.members_count = get_clan_members_count(clan_id) - 1
        session.commit()

    nickname = get_player_nickname(target_user.user_id)
    clan_logger.info(
        f"Исключение из клана: clan_id={clan_id}, user_id={target_user.user_id}, by={telegram_id}"
    )
    await message.answer(
        translate(
            "clans.kick_success",
            telegram_id,
            nickname=nickname,
            name=clan_name,
            tag=clan_tag,
        ),
        parse_mode="HTML",
    )
    await state.clear()
