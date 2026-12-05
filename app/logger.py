# Logging setup for the whole bot.
# Each task writes to its own file so server, games, moderation and clans are easy to find.
#
# Настройка логирования для всего бота.
# У каждой задачи свой файл, чтобы сервер, игры, модерация и кланы было легко искать.

import os
import sys

from loguru import logger

LOG_DIR = os.getenv("LOG_DIR", "logs")
FILE_FORMAT = "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name} | {message}"

#* Группы логов по задачам | Log groups by task
LOG_CATEGORIES = {
    "server": "Запуск, база, ошибки инфраструктуры",
    "game": "Лобби, матчи, выбор карт, результаты",
    "moderation": "Баны, муты, варны, жалобы",
    "clan": "Кланы и действия с составом",
    "activity": "Команды и callback'и пользователей",
}

logger.remove()

#* Общая консоль | Shared console output
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan> | <level>{message}</level>",
    level="INFO",
    colorize=True,
)

os.makedirs(LOG_DIR, exist_ok=True)

for category in LOG_CATEGORIES:
    category_dir = os.path.join(LOG_DIR, category)
    os.makedirs(category_dir, exist_ok=True)

    logger.add(
        os.path.join(category_dir, f"{category}_{{time:YYYY-MM-DD}}.log"),
        format=FILE_FORMAT,
        level="DEBUG",
        rotation="1 day",
        retention="30 days",
        compression="gz",
        filter=lambda record, name=category: (
            record["extra"].get("category") == name
            or (name == "server" and record["extra"].get("category") is None)
        ),
    )

#* Готовые логгеры для задач | Ready-to-use task loggers
server_logger = logger.bind(category="server")
game_logger = logger.bind(category="game")
moderation_logger = logger.bind(category="moderation")
clan_logger = logger.bind(category="clan")
activity_logger = logger.bind(category="activity")

#* Старый импорт logger теперь пишет в серверный лог | Old logger import writes to server
logger = server_logger

__all__ = [
    "activity_logger",
    "clan_logger",
    "game_logger",
    "logger",
    "moderation_logger",
    "server_logger",
]
