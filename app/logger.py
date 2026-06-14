'''
LOGGER SETUP | НАСТРОЙКА ЛОГГЕРА
#* Loguru для логов + Motor (MongoDB) для действий игроков
'''
import os
import sys
from loguru import logger
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime

#* Убираем дефолтный вывод loguru и настраиваем свой
#* Remove default loguru handler and set up custom one
logger.remove()

#* Логи в консоль (цветные) | Console logs (colored)
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan> | <level>{message}</level>",
    level="INFO",
    colorize=True,
)

#* Логи в файл (ротация) | File logs (rotation)
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

logger.add(
    os.path.join(LOG_DIR, "proxima_{time:YYYY-MM-DD}.log"),
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name} | {message}",
    level="DEBUG",
    rotation="1 day",
    retention="30 days",
    compression="gz",
)

#* MongoDB для логирования действий | MongoDB for action logging
MONGO_URI = os.getenv("MONGO_URI", "mongodb://proxima:proxima_pass@localhost:27017/")
MONGO_DB = os.getenv("MONGO_DB", "proxima_logs")

mongo_client: AsyncIOMotorClient = None
mongo_collection = None

async def setup_mongo():
    """Подключение к MongoDB | Connect to MongoDB"""
    global mongo_client, mongo_collection

    try:
        mongo_client = AsyncIOMotorClient(MONGO_URI)
        #* Проверяем подключение | Check connection
        await mongo_client.admin.command('ping')
        db = mongo_client[MONGO_DB]
        mongo_collection = db["actions"]
        #* Создаём индекс для быстрого поиска | Create index for fast search
        await mongo_collection.create_index("telegram_id")
        await mongo_collection.create_index("timestamp")
        logger.info("✅ MongoDB connected | MongoDB подключен")
    except Exception as e:
        logger.warning(f"⚠️ MongoDB not available: {e} | MongoDB недоступен")
        mongo_collection = None

async def close_mongo():
    """Закрыть подключение к MongoDB | Close MongoDB connection"""
    global mongo_client
    if mongo_client:
        mongo_client.close()
        logger.info("MongoDB connection closed | Подключение MongoDB закрыто")

async def log_action(
    telegram_id: int,
    username: str,
    action_type: str,
    details: str = "",
    extra: dict = None,
):
    """
    Логировать действие пользователя в MongoDB | Log user action to MongoDB
    action_type: command, callback, payment, registration, warn, etc.
    """
    if mongo_collection is None:
        return

    try:
        doc = {
            "telegram_id": telegram_id,
            "username": username or "unknown",
            "action_type": action_type,
            "details": details,
            "timestamp": datetime.utcnow(),
        }
        if extra:
            doc.update(extra)
        await mongo_collection.insert_one(doc)
    except Exception as e:
        logger.warning(f"Failed to log action: {e}")

#* Экспортируем logger как основной | Export logger as main
__all__ = ["logger", "setup_mongo", "close_mongo", "log_action"]
