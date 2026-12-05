'''
PLAYER REPORT HANDLER
ОБРАБОТЧИК ЖАЛОБ НА ИГРОКОВ

/report @username_or_nick reason - жалоба на игрока
Отправляется в чат из REPORT_CHAT_ID, где только бот пишет
Админ или staff нажимает "Принять заявку", бот пишет в ЛС заявителю
'''

from aiogram import Router, F, Bot
from aiogram.enums import ButtonStyle
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlmodel import Session, select
from urllib.parse import quote
from app.database.models import engine, UsersSchema, GameProfilesSchema, ReportsSchema
from app.config import config

REPORT_TOPIC_ID = 60

router = Router()

CHAT_ID = config.REPORT_CHAT_ID

def get_accept_keyboard(report_id: int, reporter_username: str, accused_identifier: str):
    '''Клавиатура для принятия заявки | Accept report keyboard'''
    initial_msg = (
        f'Здравствуйте! Я сотрудник Proxima.\n'
        f'Ваша жалоба #{report_id} на {accused_identifier} поступила ко мне.\n'
        f'Расскажите подробнее о ситуации.'
    )
    builder = InlineKeyboardBuilder()
    builder.button(
        text='✅ Принять заявку',
        callback_data=f'accept_report:{report_id}',
        style=ButtonStyle.SUCCESS,
    )
    builder.button(
        text='💬 Связаться с жалобщиком',
        url=f'https://t.me/{reporter_username}?text={quote(initial_msg)}',
        style=ButtonStyle.PRIMARY,
    )
    builder.adjust(1)
    return builder.as_markup()

@router.message(Command("report"))
async def report_player(message: Message, bot: Bot):
    '''Подать жалобу | File a complaint'''
    telegram_id = message.from_user.id
    text = message.text.strip()

    #* Проверка username у жалобщика | Check reporter's username
    if not message.from_user.username:
        await message.answer(
            '❌ <b>У вас нет username!</b>\n\n'
            'Для подачи жалобы необходимо установить username в настройках Telegram.\n'
            'Настройки → Имя пользователя → Придумайте username',
            parse_mode='HTML'
        )
        return

    #* Парсим аргументы: /report @username_or_nick причина
    #* Parse args: /report @username_or_nick reason
    parts = text.split(maxsplit=2)
    if len(parts) < 3:
        await message.answer(
            '❌ <b>Неверный формат!</b>\n\n'
            'Пример:\n'
            '<code>/report @username причина жалобы</code>\n'
            'или\n'
            '<code>/report никнейм причина жалобы</code>',
            parse_mode='HTML'
        )
        return

    identifier = parts[1].strip().lstrip('@')
    reason = parts[2]

    if len(reason) < 5:
        await message.answer(
            '❌ <b>Слишком короткая причина!</b>\n'
            'Опишите проблему подробнее (минимум 5 символов)',
            parse_mode='HTML'
        )
        return

    #* Проверяем, есть ли пользователь в БД | Check if reporter exists in DB
    with Session(engine) as session:
        user = session.exec(
            select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)
        ).first()

        if not user:
            await message.answer(
                '❌ Вы не зарегистрированы!\n'
                'Используйте /register для создания профиля',
                parse_mode='HTML'
            )
            return

        #* Создаём жалобу | Create report
        new_report = ReportsSchema(
            reporter_id=user.user_id,
            reporter_username=message.from_user.username,
            accused_identifier=identifier,
            reason=reason,
        )
        session.add(new_report)
        session.commit()
        session.refresh(new_report)
        report_id = new_report.report_id

    #* Отправляем в чат с жалобами | Send to report chat
    report_text = (
        f'🚨 <b>ЖАЛОБА #{report_id}</b>\n\n'
        f'👤 <b>Жалобщик:</b> @{message.from_user.username}\n'
        f'🎯 <b>На кого:</b> <code>{identifier}</code>\n'
        f'📝 <b>Причина:</b> {reason}\n'
        f'📅 <b>Дата:</b> {new_report.created_at.strftime("%d.%m.%Y %H:%M")}\n\n'
        f'<i>Статус: ожидает рассмотрения</i>'
    )

    try:
        sent = await bot.send_message(
            chat_id=CHAT_ID,
            message_thread_id=REPORT_TOPIC_ID,
            text=report_text,
            parse_mode='HTML',
            reply_markup=get_accept_keyboard(report_id, message.from_user.username, identifier)
        )

        #* Сохраняем ID сообщения | Save message ID
        with Session(engine) as session:
            report = session.exec(
                select(ReportsSchema).where(ReportsSchema.report_id == report_id)
            ).first()
            if report:
                report.report_chat_message_id = sent.message_id
                session.commit()

        await message.answer(
            f'✅ <b>Жалоба #{report_id} отправлена!</b>\n\n'
            f'🎯 <b>На кого:</b> <code>{identifier}</code>\n'
            f'📝 <b>Причина:</b> {reason}\n\n'
            f'<i>Ожидайте, staff рассмотрит вашу жалобу.</i>\n'
            f'⚠️ Если вы укажете ложную информацию — получите наказание.',
            parse_mode='HTML'
        )

    except Exception as e:
        await message.answer(
            '❌ Ошибка отправки жалобы. Попробуйте позже.',
            parse_mode='HTML'
        )

@router.callback_query(F.data.startswith('accept_report:'))
async def accept_report(callback: CallbackQuery, bot: Bot):
    '''Принять жалобу | Accept report'''
    admin_id = callback.from_user.id
    report_id = int(callback.data.split(':')[1])

    #* Проверяем, что нажавший — staff+ | Check if user is staff+
    from app.utils.access_checker import is_staff
    if not is_staff(admin_id):
        await callback.answer('❌ У вас нет прав для этого!', show_alert=True)
        return

    #* Проверяем username у админа | Check admin's username
    if not callback.from_user.username:
        await callback.answer(
            '❌ У вас нет username! Жертва не сможет вас проверить.\n'
            'Установите username в настройках Telegram.',
            show_alert=True
        )
        return

    with Session(engine) as session:
        report = session.exec(
            select(ReportsSchema).where(ReportsSchema.report_id == report_id)
        ).first()

        if not report:
            await callback.answer('❌ Жалоба не найдена', show_alert=True)
            return

        if report.status != 'pending':
            await callback.answer('❌ Жалоба уже обработана', show_alert=True)
            return

        #* Обновляем статус | Update status
        admin_user = session.exec(
            select(UsersSchema).where(UsersSchema.telegram_id == admin_id)
        ).first()
        if admin_user:
            report.status = 'accepted'
            report.accepted_by = admin_user.user_id
            session.commit()

        #* Находим жалобщика | Find reporter
        reporter_user = session.exec(
            select(UsersSchema).where(UsersSchema.user_id == report.reporter_id)
        ).first()

    #* Обновляем сообщение в чате | Update chat message
    try:
        admin_mention = f'@{callback.from_user.username}'
        updated_text = (
            f'🚨 <b>ЖАЛОБА #{report_id}</b>\n\n'
            f'👤 <b>Жалобщик:</b> @{report.reporter_username}\n'
            f'🎯 <b>На кого:</b> <code>{report.accused_identifier}</code>\n'
            f'📝 <b>Причина:</b> {report.reason}\n'
            f'📅 <b>Дата:</b> {report.created_at.strftime("%d.%m.%Y %H:%M")}\n\n'
            f'✅ <b>Принято:</b> {admin_mention}'
        )
        await bot.edit_message_text(
            chat_id=CHAT_ID,
            message_id=report.report_chat_message_id,
            text=updated_text,
            parse_mode='HTML'
        )
    except Exception:
        pass

    await callback.answer('✅ Заявка принята!', show_alert=True)

        #* Отправляем ЛС жалобщику | Send DM to reporter
    if reporter_user:
        try:
            dm_text = (
                f'✅ <b>Жалоба #{report_id} принята</b>\n\n'
                f'Напишите этому администратору или стаффу и предоставьте детали жалобы: @{callback.from_user.username}'
            )
            await bot.send_message(
                chat_id=reporter_user.telegram_id,
                text=dm_text,
                parse_mode='HTML'
            )
        except Exception:
            pass
