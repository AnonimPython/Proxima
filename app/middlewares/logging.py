'''
ACTION LOGGING MIDDLEWARE | ЛОГИРОВАНИЕ ДЕЙСТВИЙ ИГРОКОВ
#* Логирует команды и callback'и в Loguru
'''
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
from typing import Any
from app.logger import logger


class ActionLoggingMiddleware(BaseMiddleware):
    """Middleware для логирования действий | Middleware for action logging"""

    async def __call__(
        self,
        handler,
        event: Any,
        data: dict,
    ):
        #* Просто логируем и пропускаем | Just log and pass through
        if isinstance(event, Message) and event.text:
            action = "command" if event.text.startswith("/") else "message"
            logger.info(f"[{action}] @{event.from_user.username}: {event.text}")

        elif isinstance(event, CallbackQuery):
            logger.info(f"[callback] @{event.from_user.username}: {event.data}")

        #* Всегда передаём дальше, даже если логгер упал | Always pass through
        return await handler(event, data)
