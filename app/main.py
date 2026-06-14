'''
 ▗▄▖ ▗▖  ▗▖ ▗▄▖ ▗▖  ▗▖▗▄▄▄▖▗▖  ▗▖▗▄▄▖ ▗▖  ▗▖▗▄▄▄▖▗▖ ▗▖ ▗▄▖ ▗▖  ▗▖
▐▌ ▐▌▐▛▚▖▐▌▐▌ ▐▌▐▛▚▖▐▌  █  ▐▛▚▞▜▌▐▌ ▐▌ ▝▚▞▘   █  ▐▌ ▐▌▐▌ ▐▌▐▛▚▖▐▌
▐▛▀▜▌▐▌ ▝▜▌▐▌ ▐▌▐▌ ▝▜▌  █  ▐▌  ▐▌▐▛▀▘   ▐▌    █  ▐▛▀▜▌▐▌ ▐▌▐▌ ▝▜▌
▐▌ ▐▌▐▌  ▐▌▝▚▄▞▘▐▌  ▐▌▗▄█▄▖▐▌  ▐▌▐▌     ▐▌    █  ▐▌ ▐▌▝▚▄▞▘▐▌  ▐▌
'''

import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

#* Loguru + MongoDB
from app.logger import logger, setup_mongo, close_mongo

#* Routers
from app.handlers.start import router as start_router
from app.handlers.base_commands import router as bs_router
from app.handlers.matches import router as matches_router
from app.handlers.clans import router as clans_router
from app.handlers.personal.admin import router as admin_router
from app.handlers.personal.moderator import router as moderator_router
from app.handlers.register_matches import router as register_matches_router
from app.handlers.warns import router as warns_router
from app.handlers.alert import router as alert_router
from app.handlers.report import router as report_router
from app.handlers.rename import router as rename_router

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
    logger.info("🚀 Starting Proxima bot | Запуск Proxima бота")

    #* Подключаем MongoDB | Connect MongoDB
    await setup_mongo()

    #* Регистрируем роутеры | Register routers
    dp.include_routers(
        start_router,
        bs_router,
        matches_router,
        clans_router,
        admin_router,
        moderator_router,
        register_matches_router,
        warns_router,
        alert_router,
        report_router,
        rename_router,
    )

    logger.info("✅ Bot started | Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("❌ Bot stopped | Бот остановлен")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
    finally:
        asyncio.run(close_mongo())
