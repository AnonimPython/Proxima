# Clan creation flow.
# Collects the name and tag, then writes the clan and its owner to the database.
#
# Создание клана.
# Собирает название и тег, затем сохраняет клан и его владельца в базу.

import re
from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlmodel import Session, select

from app.database.clans import get_user_clan
from app.database.users import get_user_db_id
from app.database.models import ClanMembersSchema, ClansSchema, engine, moscow_tz
from app.localization import translate
from app.logger import clan_logger

from .keyboards import build_create_confirm_keyboard
from .service import get_player_nickname
from .states import ClanCreationStates

router = Router(name="clans.create")


@router.callback_query(F.data == "clan_create")
async def clan_create_start(callback: CallbackQuery, state: FSMContext):
    telegram_id = callback.from_user.id
    user_id = get_user_db_id(telegram_id)

    if not user_id:
        await callback.answer("❌ Сначала зарегистрируйтесь")
        return

    clan, _ = get_user_clan(user_id)
    if clan:
        await callback.answer(translate("clans.already_in_clan", telegram_id))
        return

    await state.set_state(ClanCreationStates.waiting_for_name)
    await callback.message.edit_text(
        translate("clans.enter_name", telegram_id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(ClanCreationStates.waiting_for_name)
async def clan_create_name(message: Message, state: FSMContext):
    name = message.text.strip()

    if len(name) > 32 or len(name) < 2:
        await message.answer("❌ Название от 2 до 32 символов")
        return

    if not re.match(r"^[a-zA-Zа-яА-Я0-9\s_-]+$", name):
        await message.answer("❌ Только буквы, цифры, пробелы, _ и -")
        return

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
        translate("clans.enter_tag", message.from_user.id),
        parse_mode="HTML",
    )


@router.message(ClanCreationStates.waiting_for_tag)
async def clan_create_tag(message: Message, state: FSMContext):
    tag = message.text.strip().upper()

    if len(tag) > 6 or len(tag) < 1:
        await message.answer("❌ Тег от 1 до 6 символов")
        return

    if not re.match(r"^[A-Za-zА-Яа-я0-9]+$", tag):
        await message.answer("❌ Только буквы и цифры")
        return

    data = await state.get_data()
    clan_name = data.get("clan_name")

    await state.update_data({"clan_tag": tag})

    await message.answer(
        translate(
            "clans.confirm",
            message.from_user.id,
            name=clan_name,
            tag=tag,
        ),
        reply_markup=build_create_confirm_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "clan_pay")
async def clan_process_payment(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    clan_name = data.get("clan_name")
    tag = data.get("clan_tag")

    await callback.answer()
    await create_clan(callback, state, clan_name, tag, paid=True)

    expires = (datetime.now(moscow_tz) + timedelta(days=30)).strftime("%d.%m.%Y")
    await callback.message.answer(
        f"✅ <b>Оплата успешна</b>\n\n"
        f"Клан <b>{clan_name}</b> активен до <b>{expires}</b>\n"
        f"<i>Режим заморозки — реального списания не было</i>",
        parse_mode="HTML",
    )


async def create_clan(
    event,
    state: FSMContext,
    clan_name: str,
    tag: str,
    paid: bool = False,
):
    telegram_id = event.from_user.id
    user_id = get_user_db_id(telegram_id)
    if not user_id:
        if isinstance(event, CallbackQuery):
            await event.answer("❌ Ошибка")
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
        clan_id = clan.clan_id

        membership = ClanMembersSchema(
            clan_id=clan.clan_id,
            user_id=user_id,
            role="owner",
            joined_at=now,
        )
        session.add(membership)
        session.commit()

    clan_logger.info(
        f"Создан клан: id={clan_id}, name={clan_name}, tag={tag}, owner_id={user_id}"
    )

    nickname = get_player_nickname(user_id)
    date_str = now.strftime("%d.%m.%Y")

    text = translate(
        "clans.created",
        telegram_id,
        name=clan_name,
        tag=tag,
        nickname=nickname,
        date=date_str,
    )

    if isinstance(event, CallbackQuery):
        await event.message.edit_text(text, parse_mode="HTML")
    else:
        await event.answer(text, parse_mode="HTML")

    await state.clear()


@router.callback_query(F.data == "clan_cancel")
async def clan_cancel(callback: CallbackQuery, state: FSMContext):
    clan_logger.info(f"Создание клана отменено: telegram_id={callback.from_user.id}")
    await state.clear()
    await callback.message.edit_text("❌ Создание клана отменено")
    await callback.answer()
