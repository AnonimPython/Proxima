'''
ACTION LOGGING MIDDLEWARE | ЛОГИРОВАНИЕ ДЕЙСТВИЙ ИГРОКОВ

Writes commands and callbacks to Loguru files and the SQL database.
Пишет команды и callback в файлы Loguru и в SQL-базу.
'''

import asyncio
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from app.database.action_logs import log_action
from app.logger import activity_logger


class ActionLoggingMiddleware(BaseMiddleware):
    """Middleware для логирования действий | Middleware for action logging"""

    async def __call__(
        self,
        handler,
        event: Any,
        data: dict,
    ):
        #* Логируем и пропускаем дальше | Log and pass through
        if isinstance(event, Message) and event.text:
            action = "command" if event.text.startswith("/") else "message"
            user = event.from_user
            username = user.username if user else None
            activity_logger.info(f"[{action}] @{username}: {event.text}")

            if user:
                await asyncio.to_thread(
                    log_action,
                    user.id,
                    username,
                    action,
                    event.text,
                )

        elif isinstance(event, CallbackQuery):
            user = event.from_user
            username = user.username if user else None
            activity_logger.info(f"[callback] @{username}: {event.data}")

            if user:
                await asyncio.to_thread(
                    log_action,
                    user.id,
                    username,
                    "callback",
                    event.data or "",
                )

        #* Всегда передаём дальше, даже если логгер упал | Always pass through
        return await handler(event, data)
