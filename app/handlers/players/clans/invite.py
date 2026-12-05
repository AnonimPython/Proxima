# Clan invites.
# Owners send invites by username or Telegram ID, and players accept or decline them.
#
# Приглашения в клан.
# Владелец приглашает по username или Telegram ID, игрок принимает или отклоняет.

from datetime import datetime

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlmodel import Session, select

from app.database.clans import get_clan_members_count, get_user_clan
from app.database.users import get_user_db_id
from app.database.models import ClanMembersSchema, ClansSchema, engine, moscow_tz
from app.localization import translate
from app.logger import clan_logger
from app.utils.access_checker import find_user_by_identifier

from .keyboards import build_invite_keyboard
from .states import ClanInviteStates

router = Router(name="clans.invite")


@router.callback_query(F.data == "clan_invite")
async def clan_invite_start(callback: CallbackQuery, state: FSMContext):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan or membership.role != "owner":
        await callback.answer(translate("clans.no_permission", telegram_id))
        return

    await callback.message.edit_text(
        "➕ <b>Приглашение в клан</b>\n\n"
        "Введите <b>username</b> или <b>Telegram ID</b> игрока:\n\n"
        "Примеры:\n"
        "<code>@username</code>\n"
        "<code>123456789</code>",
        parse_mode="HTML",
    )
    await state.set_state(ClanInviteStates.waiting_for_user)
    await callback.answer()


@router.message(ClanInviteStates.waiting_for_user)
async def clan_invite_process(message: Message, state: FSMContext):
    telegram_id = message.from_user.id
    identifier = message.text.strip()

    target_user, error = find_user_by_identifier(identifier)

    if error:
        await message.answer(translate("clans.invite_user_not_found", telegram_id))
        return

    target_clan, _ = get_user_clan(target_user.user_id)
    if target_clan:
        await message.answer(translate("clans.invite_already_in_clan", telegram_id))
        return

    user_id = get_user_db_id(telegram_id)
    clan, _ = get_user_clan(user_id)

    if not clan:
        await message.answer(translate("clans.no_clan", telegram_id))
        await state.clear()
        return

    try:
        await message.bot.send_message(
            chat_id=target_user.telegram_id,
            text=translate(
                "clans.invite_received",
                target_user.telegram_id,
                name=clan.name,
                tag=clan.tag,
            ),
            reply_markup=build_invite_keyboard(clan.clan_id, target_user.user_id),
            parse_mode="HTML",
        )
        clan_logger.info(
            f"Приглашение в клан: clan_id={clan.clan_id}, from={telegram_id}, to={target_user.telegram_id}"
        )
        await message.answer(
            translate(
                "clans.invite_sent",
                telegram_id,
                username=target_user.username or "player",
            )
        )
    except Exception as error:
        clan_logger.error(
            f"Не удалось отправить приглашение: clan_id={clan.clan_id}, to={target_user.telegram_id}: {error}"
        )
        await message.answer("❌ Не удалось отправить приглашение. Пользователь заблокировал бота.")

    await state.clear()


@router.callback_query(F.data.startswith("clan_accept:"))
async def clan_accept_invite(callback: CallbackQuery):
    parts = callback.data.split(":")
    if len(parts) < 3:
        await callback.answer(translate("clans.invite_expired", callback.from_user.id))
        return

    clan_id = int(parts[1])
    target_user_id = int(parts[2])

    telegram_id = callback.from_user.id
    user_db_id = get_user_db_id(telegram_id)

    if user_db_id != target_user_id:
        await callback.answer("❌ Это приглашение не для вас")
        return

    with Session(engine) as session:
        clan = session.exec(
            select(ClansSchema).where(ClansSchema.clan_id == clan_id)
        ).first()

        if not clan:
            await callback.message.edit_text(
                translate("clans.invite_expired", telegram_id)
            )
            await callback.answer()
            return

        clan_name = clan.name
        clan_tag = clan.tag

        new_member = ClanMembersSchema(
            clan_id=clan_id,
            user_id=target_user_id,
            role="member",
            joined_at=datetime.now(moscow_tz),
        )
        session.add(new_member)

        clan.members_count = get_clan_members_count(clan_id) + 1
        session.commit()

    clan_logger.info(
        f"Приглашение принято: clan_id={clan_id}, user_id={target_user_id}"
    )
    await callback.message.edit_text(
        translate("clans.invite_accepted", telegram_id, name=clan_name, tag=clan_tag),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "clan_decline")
async def clan_decline_invite(callback: CallbackQuery):
    clan_logger.info(f"Приглашение отклонено: telegram_id={callback.from_user.id}")
    await callback.message.edit_text(
        translate("clans.invite_declined", callback.from_user.id),
        parse_mode="HTML",
    )
    await callback.answer()
