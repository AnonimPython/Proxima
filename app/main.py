'''
 ▗▄▖ ▗▖  ▗▖ ▗▄▖ ▗▖  ▗▖▗▄▄▄▖▗▖  ▗▖▗▄▄▖ ▗▖  ▗▖▗▄▄▄▖▗▖ ▗▖ ▗▄▖ ▗▖  ▗▖
▐▌ ▐▌▐▛▚▖▐▌▐▌ ▐▌▐▛▚▖▐▌  █  ▐▛▚▞▜▌▐▌ ▐▌ ▝▚▞▘   █  ▐▌ ▐▌▐▌ ▐▌▐▛▚▖▐▌
▐▛▀▜▌▐▌ ▝▜▌▐▌ ▐▌▐▌ ▝▜▌  █  ▐▌  ▐▌▐▛▀▘   ▐▌    █  ▐▛▀▜▌▐▌ ▐▌▐▌ ▝▜▌
▐▌ ▐▌▐▌  ▐▌▝▚▄▞▘▐▌  ▐▌▗▄█▄▖▐▌  ▐▌▐▌     ▐▌    █  ▐▌ ▐▌▝▚▄▞▘▐▌  ▐▌
'''

# Bot entry point.
# Loads env, registers routers and starts polling.
#
# Точка входа бота.
# Загружает env, регистрирует роутеры и запускает polling.

import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

#* Логирование | Logging
from app.logger import server_logger

#* Игроки | Players
from app.handlers.players.start import router as start_router
from app.handlers.players.menu import router as menu_router
from app.handlers.players.matches import router as matches_router
from app.handlers.players.clans import router as clans_router
from app.handlers.players.register_matches import router as register_matches_router
from app.handlers.players.report import router as report_router
from app.handlers.players.rename import router as rename_router

#* Персонал | Staff
from app.handlers.staff.admin import router as admin_router
from app.handlers.staff.moderator import router as moderator_router
from app.handlers.staff.warns import router as warns_router
from app.handlers.staff.alert import router as alert_router

#* Служебные команды | Dev commands
from app.handlers.dev.buttons_demo import router as buttons_demo_router

#* Middlewares
from app.middlewares.logging import ActionLoggingMiddleware

BOT_TOKEN = os.getenv('TELEGRAM_TOKEN')

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()

#* Подключаем middleware логирования | Attach logging middleware
dp.message.middleware(ActionLoggingMiddleware())
dp.callback_query.middleware(ActionLoggingMiddleware())

async def main():
    server_logger.info("🚀 Starting Proxima bot | Запуск Proxima бота")

    #* Регистрируем роутеры | Register routers
    #* Порядок простой: игроки, персонал, служебные команды.
    #* Simple order: players, staff, dev commands.
    dp.include_routers(
        start_router,
        menu_router,
        matches_router,
        clans_router,
        register_matches_router,
        report_router,
        rename_router,
        admin_router,
        moderator_router,
        warns_router,
        alert_router,
        buttons_demo_router,
    )

    server_logger.info("✅ Bot started | Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        server_logger.info("❌ Bot stopped | Бот остановлен")
    except Exception as e:
        server_logger.error(f"Fatal error: {e}")
