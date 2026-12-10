'''
PLAYER START AND REGISTRATION | СТАРТ И РЕГИСТРАЦИЯ ИГРОКА

/start, /project, /register and the registration steps live here.
Здесь лежат /start, /project, /register и шаги регистрации.
'''

import re
import os
from aiogram import F, Router
from aiogram.enums import ButtonStyle
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from datetime import datetime
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder

#* Локализация | Localization
from app.localization import translate
from app.config import Config
#* Keyboards | Клавиатуры
from app.handlers.players.keyboards import get_main_keyboard, get_game_keyboard, get_start_keyboard
#* Database | База данных
from sqlmodel import Session, select
from app.database.models import (
    engine,
    UsersSchema,
    GameProfilesSchema,
    UserStatsSchema,
)

router = Router()

#* regex для ника: только буквы RU/EN, цифры, _, -
#* nickname regex: only RU/EN letters, digits, _, -
NICKNAME_REGEX = re.compile(r'^[a-zA-Zа-яА-ЯёЁ0-9_-]+$')

class RegistrationStates(StatesGroup):
    waiting_for_phone = State()
    waiting_for_game_id = State()
    waiting_for_nickname = State()
    waiting_for_confirmation = State()

def get_user_league(telegram_id: int):
    """Получает лигу пользователя | Get user league"""
    with Session(engine) as session:
        user_league = session.exec(
            select(GameProfilesSchema.league)
            .join(UsersSchema, GameProfilesSchema.user_id == UsersSchema.user_id)
            .where(UsersSchema.telegram_id == telegram_id)
        ).first()
    return user_league

def get_phone_keyboard():
    """Клавиатура с кнопкой отправки номера | Phone request keyboard"""
    builder = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=translate('start.phone_btn', 0), request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    return builder

def get_confirmation_keyboard():
    """Создает клавиатуру подтверждения | Creates confirmation keyboard"""
    builder = InlineKeyboardBuilder()
    builder.button(text=f"{translate('start.confirm')}\n", callback_data="confirm_registration", style=ButtonStyle.SUCCESS)
    builder.button(text=f"{translate('start.remake')}\n", callback_data="edit_registration", style=ButtonStyle.PRIMARY)
    builder.adjust(2)
    return builder.as_markup()

def validate_nickname(nickname: str) -> bool:
    """Проверяет ник на допустимые символы | Validate nickname chars"""
    return bool(NICKNAME_REGEX.match(nickname))

def is_nickname_taken(nickname: str) -> bool:
    """Проверяет, занят ли ник | Check if nickname is taken"""
    with Session(engine) as session:
        existing = session.exec(
            select(GameProfilesSchema).where(GameProfilesSchema.nickname == nickname)
        ).first()
        return existing is not None

#* у создателя проекта особая роль | creator gets special role
CREATOR_TG_ID = os.getenv('ADMIN_TELEGRAM_ID')

#* commands | команды
@router.message(CommandStart())
async def start_handler(message: Message):
    telegram_id = message.from_user.id
    username = message.from_user.username or "Игрок|Player"
    first_name = message.from_user.first_name or "Игрок|Player"
    last_name = message.from_user.last_name or ""

    with Session(engine) as session:
        statement = select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
        user = session.exec(statement).first()

        if not user:
            # Создаём пользователя | Create new user (identity = telegram_id)
            role = "creator" if str(telegram_id) == CREATOR_TG_ID else "player"
            user = UsersSchema(
                telegram_id=telegram_id,
                username=message.from_user.username,
                first_name=first_name,
                last_name=last_name,
                role=role,
            )
            session.add(user)
            session.commit()
            session.refresh(user)

            await message.answer(
                f"{translate('start.welcome', telegram_id, project_name=Config.BOT_NAME)}\n\n"
                f"{translate('start.register_prompt', telegram_id)}\n\n",
                reply_markup=get_start_keyboard()
            )
        else:
            # Синхронизируем TG-профиль, но идентификатор игрока = telegram_id (не меняется при смене username)
            changed = False
            if user.username != message.from_user.username:
                user.username = message.from_user.username
                changed = True
            if user.first_name != first_name:
                user.first_name = first_name
                changed = True
            if user.last_name != last_name:
                user.last_name = last_name
                changed = True
            if changed:
                session.add(user)
                session.commit()

            await message.answer(
                f"{translate('start.welcome_back', telegram_id, username=(message.from_user.username or first_name), project_name=Config.BOT_NAME)}\n\n"
                "Доступные команды:\n"
                "/profile - Профиль\n"
                "/lobby - Найти лобби\n"
                "/stats - Статистика\n"
                "/top - Топ игроков\n"
                "/project - Информация о проекте\n\n",
                parse_mode="HTML",
                reply_markup=get_game_keyboard()
            )

@router.message(Command("project"))
async def project_info(message: Message):
    telegram_id = message.from_user.id
    await message.answer(
        f"{translate('project_info.about', telegram_id)}\n"
        f"{translate('project_info.project_name', telegram_id, project_name=Config.BOT_NAME)}\n"
        f"{translate('project_info.game_of_project', telegram_id, game_name=Config.GAME_NAME)}\n"
        f"{translate('project_info.owner_of_bot', telegram_id)}\n",
        parse_mode="HTML",
        reply_markup=get_game_keyboard(),
        disable_web_page_preview=True
    )

@router.message(Command("register"))
async def command_register_handler(message: Message, state: FSMContext) -> None:
    """Начало регистрации — запрос номера телефона | Start reg — request phone"""
    telegram_id = message.from_user.id

    #* Проверка на username | Username check
    if not message.from_user.username:
        await message.answer(
            "❌ <b>Регистрация невозможна без username!</b>\n\n"
            "Установите <b>username</b> в настройках Telegram:\n"
            "Настройки → Имя пользователя → Придумайте username\n\n"
            "После этого повторите команду /register",
            parse_mode="HTML"
        )
        return

    with Session(engine) as session:
        user = session.exec(
            select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
        ).first()

        if not user:
            new_user = UsersSchema(
                telegram_id=telegram_id,
                username=message.from_user.username,
                first_name=message.from_user.first_name,
                last_name=message.from_user.last_name,
            )
            session.add(new_user)
            session.commit()
            session.refresh(new_user)
            user_id = new_user.user_id
        else:
            user_id = user.user_id

        existing_profile = session.exec(
            select(GameProfilesSchema).where(GameProfilesSchema.user_id == user_id)
        ).first()
        league = get_user_league(telegram_id)

        if existing_profile:
            await message.answer(
                f"{translate('register.already_exists', telegram_id)}\n\n"
                f"{translate('register.nick', telegram_id)}: {existing_profile.nickname}\n"
                f"{translate('register.id', telegram_id)}: {existing_profile.game_id}\n"
                f"{translate('register.league', telegram_id)}: {league.capitalize() if league else translate('register.starter_league', telegram_id)}"
            )
            return

    #* Запрашиваем номер телефона | Request phone number
    await state.set_data({"user_id": user_id})
    await state.set_state(RegistrationStates.waiting_for_phone)
    await message.answer(
        translate('start.phone_request', telegram_id),
        reply_markup=get_phone_keyboard(),
        parse_mode="HTML"
    )

#* Обработка номера телефона | Phone number handler
@router.message(RegistrationStates.waiting_for_phone, F.contact)
async def process_phone(message: Message, state: FSMContext):
    telegram_id = message.from_user.id
    phone = message.contact.phone_number

    #* Сохраняем номер в БД | Save phone to DB
    with Session(engine) as session:
        user = session.exec(
            select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
        ).first()
        if user:
            user.phone_number = phone
            session.commit()

    await state.update_data({"phone": phone})
    await state.set_state(RegistrationStates.waiting_for_game_id)

    await message.answer(
        f"{translate('start.phone_received', telegram_id)}\n\n"
        f"{translate('register.enter_game_id', telegram_id)}\n"
        f"{translate('register.game_id_rules', telegram_id)}",
        reply_markup=ReplyKeyboardRemove()
    )

@router.message(RegistrationStates.waiting_for_phone)
async def process_phone_wrong(message: Message, state: FSMContext):
    """Если прислали не номер телефона | If not a phone number"""
    telegram_id = message.from_user.id
    await message.answer(
        translate('start.phone_required', telegram_id),
        reply_markup=get_phone_keyboard(),
        parse_mode="HTML"
    )

@router.message(RegistrationStates.waiting_for_game_id)
async def process_game_id(message: Message, state: FSMContext) -> None:
    """Обработка ввода Game ID | Process Game ID input"""
    telegram_id = message.from_user.id
    game_id = message.text.strip()

    if not game_id.isdigit():
        await message.answer(translate('register.invalid_game_id', telegram_id))
        return

    if len(game_id) < 8:
        await message.answer(translate('register.invalid_game_id', telegram_id))
        return

    with Session(engine) as session:
        existing_game_id = session.exec(
            select(GameProfilesSchema).where(GameProfilesSchema.game_id == game_id)
        ).first()

        if existing_game_id:
            await message.answer(translate('register.game_id_taken', telegram_id))
            return

    await state.update_data({"game_id": game_id})
    await state.set_state(RegistrationStates.waiting_for_nickname)

    await message.answer(
        f"{translate('register.enter_nickname', telegram_id)}\n"
        f"{translate('register.nickname_rules', telegram_id)}\n"
        f"{translate('start.nickname_rules_extra', telegram_id)}"
    )

@router.message(RegistrationStates.waiting_for_nickname)
async def process_nickname(message: Message, state: FSMContext) -> None:
    """Обработка ввода никнейма | Process nickname input"""
    telegram_id = message.from_user.id
    nickname = message.text.strip()

    #* Проверка длины | Length check
    if len(nickname) > 16 or len(nickname) < 2:
        await message.answer(translate('register.invalid_nickname', telegram_id))
        return

    #* Проверка на спецсимволы | Special chars check
    if not validate_nickname(nickname):
        await message.answer(translate('start.nickname_invalid_chars', telegram_id))
        return

    #* Проверка на уникальность | Uniqueness check
    if is_nickname_taken(nickname):
        await message.answer(translate('start.nickname_taken', telegram_id))
        return

    await state.update_data({"nickname": nickname})
    await state.set_state(RegistrationStates.waiting_for_confirmation)

    data = await state.get_data()
    game_id = data.get("game_id")

    await message.answer(
        f"📋 <b>ПОДТВЕРЖДЕНИЕ РЕГИСТРАЦИИ</b>\n\n"
        f"✅ <b>Ваш профиль:</b>\n"
        f"▫️ Ник: <b>{nickname}</b>\n"
        f"▫️ Game ID: <b>{game_id}</b>\n"
        f"▫️ Лига: <b>Free</b>\n\n"
        f"<i>Всё верно?</i>",
        parse_mode="HTML",
        reply_markup=get_confirmation_keyboard()
    )

@router.callback_query(F.data == "confirm_registration")
async def confirm_registration(callback: CallbackQuery, state: FSMContext):
    """Подтверждение регистрации | Confirm registration"""
    telegram_id = callback.from_user.id

    data = await state.get_data()
    user_id = data.get("user_id")
    game_id = data.get("game_id")
    nickname = data.get("nickname")

    #* Финальная проверка уникальности ника | Final nickname uniqueness check
    if is_nickname_taken(nickname):
        await callback.message.edit_text(translate('start.nickname_taken', telegram_id))
        await state.clear()
        await callback.answer()
        return

    with Session(engine) as session:
        new_profile = GameProfilesSchema(
            user_id=user_id,
            nickname=nickname,
            game_id=game_id,
            league="free"
        )

        session.add(new_profile)
        session.commit()
        session.refresh(new_profile)

        new_stats = UserStatsSchema(
            user_id=user_id,
            profile_id=new_profile.game_profile_id
        )
        session.add(new_stats)
        session.commit()

    await state.clear()

    league = get_user_league(telegram_id)
    await callback.message.edit_text(
        f"{translate('register.complete', telegram_id)}\n\n"
        f"✅ <b>Ваш игровой профиль:</b>\n"
        f"▫️ Ник: <b>{nickname}</b>\n"
        f"▫️ Game ID: <b>{game_id}</b>\n"
        f"▫️ Лига: <b>{league.capitalize() if league else 'Free'}</b>\n\n"
        f"Теперь вы можете использовать все функции бота!\n\n"
        f"Напишите /profile чтобы посмотреть статистику",
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "edit_registration")
async def edit_registration(callback: CallbackQuery, state: FSMContext):
    """Редактирование регистрации | Edit registration"""
    telegram_id = callback.from_user.id

    await state.set_state(RegistrationStates.waiting_for_nickname)

    await callback.message.edit_text(
        f"{translate('register.enter_nickname', telegram_id)}\n"
        f"{translate('register.nickname_rules', telegram_id)}"
    )
    await callback.answer("✏️ Введите новый никнейм")

#! testing how bot work in groups and supergroups | тестирование работы бота в группах
CHAT_ID = os.getenv('CHAT_ID_SPEAKING')
#* Пустышка — удалить после тестов | Placeholder — remove after tests
