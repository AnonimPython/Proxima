'''
CLAN SYSTEM | СИСТЕМА КЛАНОВ
'''
#! Working version | Рабочая версия

import re
import os
from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.types import Message, CallbackQuery
#* Заморожено: оплата | Frozen: payment
# from aiogram.types import LabeledPrice, PreCheckoutQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from datetime import datetime, timedelta
from sqlmodel import Session, select
from app.database.models import engine, UsersSchema, GameProfilesSchema, ClansSchema, ClanMembersSchema
from app.localization import translate
from zoneinfo import ZoneInfo

router = Router()
moscow_tz = ZoneInfo("Europe/Moscow")

#* Заморожено: стоимость и состояние оплаты | Frozen: cost and payment state
# CLAN_COST_STARS = 100
#* Заморожено: стоимость и состояние оплаты | Frozen: cost and payment state
# CLAN_COST_STARS = 100

#* ID создателя для тестового режима | Creator ID for test mode
CREATOR_TG_ID = os.getenv('ADMIN_TELEGRAM_ID')

class ClanCreationStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_tag = State()
    # waiting_for_payment = State()  #* Заморожено | Frozen

class ClanInviteStates(StatesGroup):
    waiting_for_user = State()

#* Вспомогательные функции | Helper functions

def get_user_clan(user_id: int):
    """Получить клан пользователя | Get user's clan"""
    with Session(engine) as session:
        membership = session.exec(
            select(ClanMembersSchema).where(ClanMembersSchema.user_id == user_id)
        ).first()
        if membership:
            clan = session.exec(
                select(ClansSchema).where(ClansSchema.clan_id == membership.clan_id)
            ).first()
            return clan, membership
        return None, None

def get_clan_members_count(clan_id: int) -> int:
    """Количество участников клана | Get clan members count"""
    with Session(engine) as session:
        members = session.exec(
            select(ClanMembersSchema).where(ClanMembersSchema.clan_id == clan_id)
        ).all()
        return len(members)

def get_clan_owner_nickname(clan) -> str:
    """Получить ник владельца клана | Get clan owner nickname"""
    with Session(engine) as session:
        profile = session.exec(
            select(GameProfilesSchema).where(GameProfilesSchema.user_id == clan.owner_id)
        ).first()
        return profile.nickname if profile else "Unknown"

def get_player_nickname(user_id: int) -> str:
    """Получить ник игрока | Get player nickname"""
    with Session(engine) as session:
        profile = session.exec(
            select(GameProfilesSchema).where(GameProfilesSchema.user_id == user_id)
        ).first()
        return profile.nickname if profile else "Unknown"

def build_clan_menu(telegram_id: int) -> str:
    """Построить меню клана | Build clan menu"""
    user_id = get_user_db_id(telegram_id)
    if not user_id:
        return None, None

    clan, membership = get_user_clan(user_id)
    if not clan:
        return translate('clans.no_clan', telegram_id), None

    role = "👑 Owner" if membership.role == "owner" else "👤 Member"
    count = get_clan_members_count(clan.clan_id)

    text = translate('clans.user_clan_info', telegram_id, name=clan.name, tag=clan.tag, role=role, count=count)
    return text, (clan, membership)

def get_user_db_id(telegram_id: int):
    """Получить user_id из БД по telegram_id | Get user_id from DB"""
    with Session(engine) as session:
        user = session.exec(
            select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
        ).first()
        return user.user_id if user else None

def build_main_keyboard(has_clan: bool, is_owner: bool = False):
    """Построить клавиатуру меню клана | Build clan menu keyboard"""
    builder = InlineKeyboardBuilder()

    if has_clan:
        if is_owner:
            builder.button(text=translate('clans.invite_btn'), callback_data="clan_invite")
            builder.button(text=translate('clans.kick_btn'), callback_data="clan_kick")
        builder.button(text=translate('clans.members_btn'), callback_data="clan_members")
        builder.button(text=translate('clans.info_btn'), callback_data="clan_info")
        if not is_owner:
            builder.button(text=translate('clans.leave_btn'), callback_data="clan_leave")
        if is_owner:
            builder.button(text=translate('clans.disband_btn'), callback_data="clan_disband_confirm")
        builder.adjust(2)
    else:
        builder.button(text=translate('clans.create_btn'), callback_data="clan_create")
        builder.adjust(1)

    return builder.as_markup()

#* Основные команды | Main commands

@router.message(Command("clan"))
async def clan_command(message: Message):
    """Главное меню кланов | Clan main menu"""
    telegram_id = message.from_user.id
    user_id = get_user_db_id(telegram_id)

    if not user_id:
        await message.answer("❌ Сначала зарегистрируйтесь через /register")
        return

    clan, membership = get_user_clan(user_id)
    is_owner = membership.role == "owner" if membership else False

    text = translate('clans.menu', telegram_id)
    if clan:
        clan_text, _ = build_clan_menu(telegram_id)
        if clan_text:
            text = clan_text

    await message.answer(
        text,
        reply_markup=build_main_keyboard(bool(clan), is_owner),
        parse_mode="HTML"
    )

#* Создание клана | Clan creation flow

@router.callback_query(F.data == "clan_create")
async def clan_create_start(callback: CallbackQuery, state: FSMContext):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    if not user_id:
        await callback.answer("❌ Сначала зарегистрируйтесь")
        return

    #* Проверяем, не в клане ли уже | Check if already in clan
    clan, _ = get_user_clan(user_id)
    if clan:
        await callback.answer(translate('clans.already_in_clan', telegram_id))
        return

    await state.set_state(ClanCreationStates.waiting_for_name)
    await callback.message.edit_text(
        translate('clans.enter_name', telegram_id),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(ClanCreationStates.waiting_for_name)
async def clan_create_name(message: Message, state: FSMContext):
    telegram_id = message.from_user.id
    name = message.text.strip()

    #* Валидация названия | Name validation
    if len(name) > 32 or len(name) < 2:
        await message.answer("❌ Название от 2 до 32 символов")
        return

    if not re.match(r'^[a-zA-Zа-яА-Я0-9\s_-]+$', name):
        await message.answer("❌ Только буквы, цифры, пробелы, _ и -")
        return

    #* Проверка на уникальность | Check uniqueness
    with Session(engine) as session:
        existing = session.exec(
            select(ClansSchema).where(ClansSchema.name == name)
        ).first()
        if existing:
            await message.answer("❌ Клан с таким названием уже существует")
            return

    await state.update_data({"clan_name": name})
    await state.set_state(ClanCreationStates.waiting_for_tag)
    await message.answer(
        translate('clans.enter_tag', telegram_id),
        parse_mode="HTML"
    )

@router.message(ClanCreationStates.waiting_for_tag)
async def clan_create_tag(message: Message, state: FSMContext):
    telegram_id = message.from_user.id
    tag = message.text.strip().upper()

    #* Валидация тега | Tag validation
    if len(tag) > 6 or len(tag) < 1:
        await message.answer("❌ Тег от 1 до 6 символов")
        return

    if not re.match(r'^[A-Za-zА-Яа-я0-9]+$', tag):
        await message.answer("❌ Только буквы и цифры")
        return

    data = await state.get_data()
    clan_name = data.get("clan_name")

    await state.update_data({"clan_tag": tag})

    #* Показываем подтверждение | Show confirmation
    builder = InlineKeyboardBuilder()
    builder.button(text=translate('clans.confirm_btn'), callback_data="clan_pay")
    builder.button(text="❌ Отмена", callback_data="clan_cancel")
    builder.adjust(1)

    await message.answer(
        translate('clans.confirm', telegram_id, name=clan_name, tag=tag),
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )

@router.callback_query(F.data == "clan_pay")
async def clan_process_payment(callback: CallbackQuery, state: FSMContext):
    telegram_id = callback.from_user.id
    data = await state.get_data()
    clan_name = data.get("clan_name")
    tag = data.get("clan_tag")

    #* Заглушка: оплата заморожена, клан создаётся сразу | Stub: payment frozen, clan created instantly
    await callback.answer()
    await create_clan(callback, state, clan_name, tag, paid=True)

    expires = (datetime.now(moscow_tz) + timedelta(days=30)).strftime('%d.%m.%Y')
    await callback.message.answer(
        f"✅ <b>Оплата успешна</b>\n\n"
        f"Клан <b>{clan_name}</b> активен до <b>{expires}</b>\n"
        f"<i>Режим заморозки — реального списания не было</i>",
        parse_mode="HTML"
    )

#* Заморожено: реальная оплата через Telegram Stars | Frozen: real Telegram Stars payment
# @router.callback_query(F.data == "clan_pay")
# async def clan_process_payment(callback: CallbackQuery, state: FSMContext):
#     telegram_id = callback.from_user.id
#     data = await state.get_data()
#     clan_name = data.get("clan_name")
#     tag = data.get("clan_tag")
#
#     if str(telegram_id) == CREATOR_TG_ID:
#         await create_clan(callback, state, clan_name, tag, paid=True)
#         return
#
#     prices = [LabeledPrice(label=translate('clans.invoice_title'), amount=CLAN_COST_STARS)]
#     await callback.message.edit_text(
#         translate('clans.payment', telegram_id, name=clan_name, tag=tag),
#         parse_mode="HTML"
#     )
#     await callback.bot.send_invoice(
#         chat_id=telegram_id,
#         title=translate('clans.invoice_title'),
#         description=translate('clans.invoice_desc', telegram_id, name=clan_name, tag=tag),
#         payload=f"create_clan:{clan_name}:{tag}",
#         provider_token="",
#         currency="XTR",
#         prices=prices,
#     )
#     await state.set_state(ClanCreationStates.waiting_for_payment)
#     await callback.answer()
#
# #* Обработка успешной оплаты | Handle successful payment
# @router.message(F.successful_payment)
# async def handle_successful_payment(message: Message, state: FSMContext):
#     telegram_id = message.from_user.id
#     payload = message.successful_payment.invoice_payload
#     if payload.startswith("create_clan:"):
#         parts = payload.split(":")
#         if len(parts) >= 3:
#             clan_name = parts[1]
#             tag = parts[2]
#             await create_clan(message, state, clan_name, tag, paid=True)

#* Создание клана | Create clan
async def create_clan(event, state: FSMContext, clan_name: str, tag: str, paid: bool = False):
    """Создание клана в БД | Create clan in DB"""
    if isinstance(event, CallbackQuery):
        telegram_id = event.from_user.id
        message = event.message
        answer = event.answer
        bot = event.bot
    else:
        telegram_id = event.from_user.id
        message = event
        answer = None
        bot = event.bot

    user_id = get_user_db_id(telegram_id)
    if not user_id:
        if answer:
            await answer("❌ Ошибка")
        return

    now = datetime.now(moscow_tz)

    with Session(engine) as session:
        clan = ClansSchema(
            name=clan_name,
            tag=tag,
            owner_id=user_id,
            created_at=now,
        )
        session.add(clan)
        session.commit()
        session.refresh(clan)

        membership = ClanMembersSchema(
            clan_id=clan.clan_id,
            user_id=user_id,
            role="owner",
            joined_at=now,
        )
        session.add(membership)
        session.commit()

    nickname = get_player_nickname(user_id)
    date_str = now.strftime('%d.%m.%Y')

    text = translate('clans.created', telegram_id, name=clan_name, tag=tag, nickname=nickname, date=date_str)

    if isinstance(event, CallbackQuery):
        await event.message.edit_text(text, parse_mode="HTML")
    else:
        await event.answer(text, parse_mode="HTML")

    await state.clear()

#* Отмена создания клана | Cancel clan creation
@router.callback_query(F.data == "clan_cancel")
async def clan_cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Создание клана отменено")
    await callback.answer()

#* Информация о клане | Clan info
@router.callback_query(F.data == "clan_info")
async def clan_info_handler(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    if not user_id:
        await callback.answer("❌ Ошибка")
        return

    clan, membership = get_user_clan(user_id)
    if not clan:
        await callback.answer(translate('clans.no_clan', telegram_id))
        return

    owner_nick = get_clan_owner_nickname(clan)
    count = get_clan_members_count(clan.clan_id)
    date = clan.created_at.strftime('%d.%m.%Y')

    text = translate('clans.info', telegram_id, name=clan.name, tag=clan.tag, owner=owner_nick, count=count, date=date)
    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.answer()

#* Список участников | Members list
@router.callback_query(F.data == "clan_members")
async def clan_members_handler(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    if not user_id:
        await callback.answer("❌ Ошибка")
        return

    clan, membership = get_user_clan(user_id)
    if not clan:
        await callback.answer(translate('clans.no_clan', telegram_id))
        return

    with Session(engine) as session:
        members = session.exec(
            select(ClanMembersSchema).where(ClanMembersSchema.clan_id == clan.clan_id)
            .order_by(ClanMembersSchema.joined_at.asc())
        ).all()

    text = translate('clans.members', telegram_id, name=clan.name, tag=clan.tag)

    for m in members:
        nickname = get_player_nickname(m.user_id)
        role_icon = translate('clans.role_owner') if m.role == "owner" else translate('clans.role_member')
        date = m.joined_at.strftime('%d.%m.%Y')
        text += translate('clans.member_entry', telegram_id, role=role_icon, nickname=nickname, date=date)

    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.answer()

#* Приглашение | Invite
@router.callback_query(F.data == "clan_invite")
async def clan_invite_start(callback: CallbackQuery, state: FSMContext):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan or membership.role != "owner":
        await callback.answer(translate('clans.no_permission', telegram_id))
        return

    await callback.message.edit_text(
        "➕ <b>Приглашение в клан</b>\n\n"
        "Введите <b>username</b> или <b>Telegram ID</b> игрока:\n\n"
        "Примеры:\n"
        "<code>@username</code>\n"
        "<code>123456789</code>",
        parse_mode="HTML"
    )
    await state.set_state(ClanInviteStates.waiting_for_user)
    await callback.answer()

@router.message(ClanInviteStates.waiting_for_user)
async def clan_invite_process(message: Message, state: FSMContext):
    telegram_id = message.from_user.id
    identifier = message.text.strip()

    from app.utils.access_checker import find_user_by_identifier
    target_user, error = find_user_by_identifier(identifier)

    if error:
        await message.answer(translate('clans.invite_user_not_found', telegram_id))
        return

    #* Проверяем, не в клане ли | Check if already in clan
    target_clan, _ = get_user_clan(target_user.user_id)
    if target_clan:
        await message.answer(translate('clans.invite_already_in_clan', telegram_id))
        return

    user_id = get_user_db_id(telegram_id)
    clan, _ = get_user_clan(user_id)

    if not clan:
        await message.answer(translate('clans.no_clan', telegram_id))
        await state.clear()
        return

    #* Отправляем приглашение | Send invite
    builder = InlineKeyboardBuilder()
    accept_data = f"clan_accept:{clan.clan_id}:{target_user.user_id}"
    builder.button(text=translate('clans.invite_accept'), callback_data=accept_data)
    builder.button(text=translate('clans.invite_decline'), callback_data="clan_decline")
    builder.adjust(2)

    try:
        await message.bot.send_message(
            chat_id=target_user.telegram_id,
            text=translate('clans.invite_received', target_user.telegram_id, name=clan.name, tag=clan.tag),
            reply_markup=builder.as_markup(),
            parse_mode="HTML"
        )
        await message.answer(
            translate('clans.invite_sent', telegram_id, username=target_user.username or "player")
        )
    except:
        await message.answer("❌ Не удалось отправить приглашение. Пользователь заблокировал бота.")

    await state.clear()

#* Принятие приглашения | Accept invite
@router.callback_query(F.data.startswith("clan_accept:"))
async def clan_accept_invite(callback: CallbackQuery):
    parts = callback.data.split(":")
    if len(parts) < 3:
        await callback.answer(translate('clans.invite_expired'))
        return

    clan_id = int(parts[1])
    target_user_id = int(parts[2])

    telegram_id = callback.from_user.id
    user = callback.from_user
    user_db_id = get_user_db_id(telegram_id)

    if user_db_id != target_user_id:
        await callback.answer("❌ Это приглашение не для вас")
        return

    #* Проверяем, существует ли ещё клан | Check if clan still exists
    with Session(engine) as session:
        clan = session.exec(
            select(ClansSchema).where(ClansSchema.clan_id == clan_id)
        ).first()

        if not clan:
            await callback.message.edit_text(translate('clans.invite_expired'))
            await callback.answer()
            return

        #* Добавляем участника | Add member
        new_member = ClanMembersSchema(
            clan_id=clan_id,
            user_id=target_user_id,
            role="member",
            joined_at=datetime.now(moscow_tz),
        )
        session.add(new_member)

        clan.members_count = get_clan_members_count(clan_id) + 1
        session.commit()

    await callback.message.edit_text(
        translate('clans.invite_accepted', telegram_id, name=clan.name, tag=clan.tag),
        parse_mode="HTML"
    )
    await callback.answer()

#* Отклонение приглашения | Decline invite
@router.callback_query(F.data == "clan_decline")
async def clan_decline_invite(callback: CallbackQuery):
    await callback.message.edit_text(
        translate('clans.invite_declined', callback.from_user.id),
        parse_mode="HTML"
    )
    await callback.answer()

#* Выход из клана | Leave clan
@router.callback_query(F.data == "clan_leave")
async def clan_leave_confirm(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan:
        await callback.answer(translate('clans.no_clan', telegram_id))
        return

    if membership.role == "owner":
        await callback.answer(translate('clans.leave_owner_forbidden', telegram_id))
        return

    builder = InlineKeyboardBuilder()
    builder.button(text=translate('clans.leave_confirm_btn'), callback_data="clan_leave_yes")
    builder.button(text=translate('clans.leave_cancel_btn'), callback_data="clan_leave_no")
    builder.adjust(2)

    await callback.message.edit_text(
        translate('clans.leave_confirm', telegram_id),
        reply_markup=builder.as_markup()
    )
    await callback.answer()

@router.callback_query(F.data == "clan_leave_yes")
async def clan_leave_execute(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan or membership.role == "owner":
        await callback.answer(translate('clans.leave_owner_forbidden', telegram_id))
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

    await callback.message.edit_text(
        translate('clans.leave_success', telegram_id),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "clan_leave_no")
async def clan_leave_cancel(callback: CallbackQuery):
    await clan_command(callback.message)
    await callback.answer()

#* Расформирование клана | Disband clan
@router.callback_query(F.data == "clan_disband_confirm")
async def clan_disband_confirm(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan or membership.role != "owner":
        await callback.answer(translate('clans.no_permission', telegram_id))
        return

    builder = InlineKeyboardBuilder()
    builder.button(text=translate('clans.disband_confirm_btn'), callback_data="clan_disband_yes")
    builder.button(text="❌ Отмена", callback_data="clan_leave_no")
    builder.adjust(1)

    await callback.message.edit_text(
        translate('clans.disband_confirm', telegram_id),
        reply_markup=builder.as_markup()
    )
    await callback.answer()

@router.callback_query(F.data == "clan_disband_yes")
async def clan_disband_execute(callback: CallbackQuery):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan or membership.role != "owner":
        await callback.answer(translate('clans.no_permission', telegram_id))
        return

    with Session(engine) as session:
        clan = session.exec(
            select(ClansSchema).where(ClansSchema.clan_id == clan.clan_id)
        ).first()
        if not clan:
            await callback.answer(translate('clans.no_clan', telegram_id))
            return
        members = session.exec(
            select(ClanMembersSchema).where(ClanMembersSchema.clan_id == clan.clan_id)
        ).all()
        for m in members:
            session.delete(m)
        session.delete(clan)
        session.commit()

    await callback.message.edit_text(
        translate('clans.disband_success', telegram_id),
        parse_mode="HTML"
    )
    await callback.answer()

#* Исключение из клана | Kick from clan
@router.callback_query(F.data == "clan_kick")
async def clan_kick_start(callback: CallbackQuery, state: FSMContext):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    clan, membership = get_user_clan(user_id)
    if not clan or membership.role != "owner":
        await callback.answer(translate('clans.no_permission', telegram_id))
        return

    await callback.message.edit_text(
        "🔴 <b>Исключение из клана</b>\n\n"
        "Введите <b>username</b> игрока для исключения:\n\n"
        "Пример: <code>@username</code>",
        parse_mode="HTML"
    )
    await state.set_state("clan_kick_waiting")
    await callback.answer()

@router.message(StateFilter("clan_kick_waiting"), F.text)
async def clan_kick_process(message: Message, state: FSMContext):

    telegram_id = message.from_user.id
    identifier = message.text.strip()

    from app.utils.access_checker import find_user_by_identifier
    target_user, error = find_user_by_identifier(identifier)

    if error:
        await message.answer(translate('clans.kick_not_in_clan', telegram_id))
        return

    user_id = get_user_db_id(telegram_id)
    clan, membership = get_user_clan(user_id)

    if not clan or membership.role != "owner":
        await message.answer(translate('clans.no_permission', telegram_id))
        await state.clear()
        return

    #* Проверяем, что цель в том же клане | Check target is in same clan
    target_clan, target_membership = get_user_clan(target_user.user_id)
    if not target_clan or target_clan.clan_id != clan.clan_id:
        await message.answer(translate('clans.kick_not_in_clan', telegram_id))
        await state.clear()
        return

    if target_membership.role == "owner":
        await message.answer(translate('clans.kick_not_owner', telegram_id))
        await state.clear()
        return

    with Session(engine) as session:
        target_membership = session.exec(
            select(ClanMembersSchema).where(
                ClanMembersSchema.user_id == target_user.user_id,
                ClanMembersSchema.clan_id == clan.clan_id
            )
        ).first()
        clan = session.exec(
            select(ClansSchema).where(ClansSchema.clan_id == clan.clan_id)
        ).first()
        if target_membership and clan:
            session.delete(target_membership)
            clan.members_count = get_clan_members_count(clan.clan_id) - 1
        session.commit()

    nickname = get_player_nickname(target_user.user_id)
    await message.answer(
        translate('clans.kick_success', telegram_id, nickname=nickname, name=clan.name, tag=clan.tag),
        parse_mode="HTML"
    )
    await state.clear()
