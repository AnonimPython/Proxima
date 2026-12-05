# Clan keyboards.
# All clan menus, confirmations and invite buttons are built in one place.
#
# Клавиатуры кланов.
# Меню, подтверждения и кнопки приглашений собираются в одном месте.

from aiogram.enums import ButtonStyle
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.localization import translate


def build_main_keyboard(has_clan: bool, is_owner: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if has_clan:
        if is_owner:
            builder.button(
                text=translate("clans.invite_btn"),
                callback_data="clan_invite",
                style=ButtonStyle.SUCCESS,
            )
            builder.button(
                text=translate("clans.kick_btn"),
                callback_data="clan_kick",
                style=ButtonStyle.DANGER,
            )
        builder.button(
            text=translate("clans.members_btn"),
            callback_data="clan_members",
            style=ButtonStyle.PRIMARY,
        )
        builder.button(
            text=translate("clans.info_btn"),
            callback_data="clan_info",
            style=ButtonStyle.PRIMARY,
        )
        if not is_owner:
            builder.button(
                text=translate("clans.leave_btn"),
                callback_data="clan_leave",
                style=ButtonStyle.DANGER,
            )
        if is_owner:
            builder.button(
                text=translate("clans.disband_btn"),
                callback_data="clan_disband_confirm",
                style=ButtonStyle.DANGER,
            )
        builder.adjust(2)
    else:
        builder.button(
            text=translate("clans.create_btn"),
            callback_data="clan_create",
            style=ButtonStyle.SUCCESS,
        )
        builder.adjust(1)

    return builder.as_markup()


def build_create_confirm_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translate("clans.confirm_btn"),
        callback_data="clan_pay",
        style=ButtonStyle.SUCCESS,
    )
    builder.button(text="❌ Отмена", callback_data="clan_cancel", style=ButtonStyle.DANGER)
    builder.adjust(1)
    return builder.as_markup()


def build_invite_keyboard(clan_id: int, target_user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translate("clans.invite_accept"),
        callback_data=f"clan_accept:{clan_id}:{target_user_id}",
        style=ButtonStyle.SUCCESS,
    )
    builder.button(
        text=translate("clans.invite_decline"),
        callback_data="clan_decline",
        style=ButtonStyle.DANGER,
    )
    builder.adjust(2)
    return builder.as_markup()


def build_leave_confirm_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translate("clans.leave_confirm_btn"),
        callback_data="clan_leave_yes",
        style=ButtonStyle.DANGER,
    )
    builder.button(
        text=translate("clans.leave_cancel_btn"),
        callback_data="clan_leave_no",
        style=ButtonStyle.PRIMARY,
    )
    builder.adjust(2)
    return builder.as_markup()


def build_disband_confirm_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translate("clans.disband_confirm_btn"),
        callback_data="clan_disband_yes",
        style=ButtonStyle.DANGER,
    )
    builder.button(text="❌ Отмена", callback_data="clan_leave_no", style=ButtonStyle.PRIMARY)
    builder.adjust(1)
    return builder.as_markup()
