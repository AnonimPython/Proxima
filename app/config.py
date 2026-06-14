text='''
 ▗▄▖ ▗▖  ▗▖ ▗▄▖ ▗▖  ▗▖▗▄▄▄▖▗▖  ▗▖▗▄▄▖ ▗▖  ▗▖▗▄▄▄▖▗▖ ▗▖ ▗▄▖ ▗▖  ▗▖
▐▌ ▐▌▐▛▚▖▐▌▐▌ ▐▌▐▛▚▖▐▌  █  ▐▛▚▞▜▌▐▌ ▐▌ ▝▚▞▘   █  ▐▌ ▐▌▐▌ ▐▌▐▛▚▖▐▌
▐▛▀▜▌▐▌ ▝▜▌▐▌ ▐▌▐▌ ▝▜▌  █  ▐▌  ▐▌▐▛▀▘   ▐▌    █  ▐▛▀▜▌▐▌ ▐▌▐▌ ▝▜▌
▐▌ ▐▌▐▌  ▐▌▝▚▄▞▘▐▌  ▐▌▗▄█▄▖▐▌  ▐▌▐▌     ▐▌    █  ▐▌ ▐▌▝▚▄▞▘▐▌  ▐▌
'''
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Настройка бота | Bot settings
    BOT_NAME = "Proxima"
    GAME_NAME = "Standoff 2"

    # База данных | Database
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        f"postgresql://{os.getenv('POSTGRES_USER', 'proxima')}:{os.getenv('POSTGRES_PASSWORD', 'proxima_pass')}@"
        f"{os.getenv('POSTGRES_HOST', 'localhost')}:{os.getenv('POSTGRES_PORT', '5432')}/"
        f"{os.getenv('POSTGRES_DB', 'proxima_db')}"
    )

    # MongoDB | Логи
    MONGO_URI = os.getenv(
        "MONGO_URI",
        f"mongodb://{os.getenv('MONGO_USER', 'proxima')}:{os.getenv('MONGO_PASS', 'proxima_pass')}@"
        f"{os.getenv('MONGO_HOST', 'localhost')}:{os.getenv('MONGO_PORT', '27017')}/"
    )

    # Чат для репортов | Report chat
    REPORT_CHAT_ID = int(os.getenv("REPORT_CHAT_ID", "-1003025342414"))

config = Config()

url = "https://github.com/AnonimPython/"
link_code = f"\033]8;;{url}\033\\{text}\033]8;;\033\\"
print(link_code)
