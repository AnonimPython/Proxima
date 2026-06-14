'''
ALERT SYSTEM | СИСТЕМА УВЕДОМЛЕНИЙ ДЛЯ СОЗДАТЕЛЯ
'''

import os
import asyncio
from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command
from sqlmodel import Session, select
from app.database.models import engine, UsersSchema
from app.localization import translate
from app.utils.access_checker import is_creator

router = Router()

@router.message(Command("alert"))
async def alert_command(message: Message):
    """Отправить уведомление всем игрокам | Send notification to all players"""
    telegram_id = message.from_user.id

    #* Только создатель | Only creator
    if not is_creator(telegram_id):
        await message.answer(translate('alert.no_rights', telegram_id))
        return

    text = message.text.removeprefix('/alert').strip()
    if not text:
        await message.answer(translate('alert.wrong_format', telegram_id), parse_mode="HTML")
        return

    #* Получаем всех пользователей | Get all users
    with Session(engine) as session:
        users = session.exec(select(UsersSchema)).all()

    total = len(users)
    sent = 0

    msg = await message.answer(
        translate('alert.sending', telegram_id, count=total)
    )

    #* Рассылка | Broadcast
    for user in users:
        try:
            await message.bot.send_message(
                chat_id=user.telegram_id,
                text=f"📢 <b>УВЕДОМЛЕНИЕ ОТ АДМИНИСТРАЦИИ</b>\n\n{text}",
                parse_mode="HTML"
            )
            sent += 1
        except:
            pass

        #* Каждые 10 отправок — обновление статуса | Update status every 10 sends
        if sent % 10 == 0:
            try:
                await msg.edit_text(
                    translate('alert.progress', telegram_id, sent=sent, total=total)
                )
            except:
                pass

    await msg.edit_text(
        translate('alert.sent', telegram_id, count=sent)
    )
