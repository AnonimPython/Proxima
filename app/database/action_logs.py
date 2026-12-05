# User action logging in the main SQL database.
# The bot stores commands, messages and callbacks here instead of a separate database.
#
# Запись действий пользователей в основную SQL-базу.
# Бот хранит команды, сообщения и callback'и здесь, без отдельной базы.

from sqlmodel import Session

from app.database.models import ActionLogsSchema, engine
from app.logger import server_logger


def log_action(
    telegram_id: int,
    username: str | None,
    action_type: str,
    details: str = "",
) -> None:
    """Save one user action to the SQL database. Returns None.

    Сохраняет одно действие пользователя в SQL-базу. Возвращает None.
    """
    try:
        with Session(engine) as session:
            session.add(
                ActionLogsSchema(
                    telegram_id=telegram_id,
                    username=username,
                    action_type=action_type,
                    details=details,
                )
            )
            session.commit()
    except Exception as error:
        server_logger.warning(f"Failed to save action log: {error}")
