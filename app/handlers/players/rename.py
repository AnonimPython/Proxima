'''
NICKNAME CHANGE FOR TELEGRAM STARS | СМЕНА НИКНЕЙМА ЗА ЗВЁЗДЫ
'''

import re
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, LabeledPrice
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlmodel import Session, select
from app.database.models import engine, UsersSchema, GameProfilesSchema
from app.localization import translate

router = Router()

RENAME_COST_STARS = 500
NICKNAME_PATTERN = re.compile(r'^[a-zA-Zа-яА-ЯёЁ0-9_-]{2,16}$')

class RenameStates(StatesGroup):
    waiting_for_new_nickname = State()

@router.message(Command("rename"))
async def rename_start(message: Message):
    telegram_id = message.from_user.id

    with Session(engine) as session:
        user = session.exec(
            select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
        ).first()

        if not user:
            await message.answer(
                translate('profile.not_found', telegram_id),
                parse_mode="HTML"
            )
            return

        profile = session.exec(
            select(GameProfilesSchema).where(GameProfilesSchema.user_id == user.user_id)
        ).first()

        if not profile:
            await message.answer(
                "❌ Сначала зарегистрируйте игровой профиль через /register",
                parse_mode="HTML"
            )
            return

    prices = [LabeledPrice(
        label=translate('rename.invoice_title'),
        amount=RENAME_COST_STARS
    )]

    await message.answer(
        f"{translate('rename.title', telegram_id)}\n\n"
        f"{translate('rename.cost', telegram_id, cost=RENAME_COST_STARS)}\n"
        f"Текущий ник: <b>{profile.nickname}</b>",
        parse_mode="HTML"
    )

    await message.bot.send_invoice(
        chat_id=telegram_id,
        title=translate('rename.invoice_title'),
        description=translate('rename.invoice_desc', telegram_id, username=message.from_user.username or str(telegram_id)),
        payload=f"rename:{telegram_id}",
        provider_token="",
        currency="XTR",
        prices=prices,
    )

@router.message(F.successful_payment)
async def rename_payment_success(message: Message, state: FSMContext):
    payload = message.successful_payment.invoice_payload

    if not payload.startswith("rename:"):
        return

    await state.set_state(RenameStates.waiting_for_new_nickname)
    await message.answer(
        translate('rename.prompt', message.from_user.id),
        parse_mode="HTML"
    )

@router.message(RenameStates.waiting_for_new_nickname)
async def rename_process_nickname(message: Message, state: FSMContext):
    telegram_id = message.from_user.id
    new_nickname = message.text.strip()

    if not NICKNAME_PATTERN.match(new_nickname):
        await message.answer(
            translate('rename.invalid', telegram_id),
            parse_mode="HTML"
        )
        return

    with Session(engine) as session:
        user = session.exec(
            select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
        ).first()

        if not user:
            await state.clear()
            await message.answer(translate('profile.not_found', telegram_id))
            return

        existing = session.exec(
            select(GameProfilesSchema).where(
                GameProfilesSchema.nickname == new_nickname,
                GameProfilesSchema.user_id != user.user_id
            )
        ).first()

        if existing:
            await message.answer(
                translate('rename.taken', telegram_id),
                parse_mode="HTML"
            )
            return

        profile = session.exec(
            select(GameProfilesSchema).where(GameProfilesSchema.user_id == user.user_id)
        ).first()

        if profile:
            profile.nickname = new_nickname
            session.add(profile)
            session.commit()

    await state.clear()
    await message.answer(
        translate('rename.success', telegram_id, new_nickname=new_nickname),
        parse_mode="HTML"
    )
