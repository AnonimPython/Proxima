# Player reply keyboards.
# Main menu, registered-player menu and new-player menu live here.
#
# Клавиатуры игрока.
# Главное меню, меню игрока и меню нового пользователя лежат здесь.

from aiogram.types import KeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder

from app.localization import translate


def get_main_keyboard():
    """Build the main player keyboard. Returns ReplyKeyboardMarkup.

    Собирает главную клавиатуру игрока. Возвращает ReplyKeyboardMarkup.
    """
    builder = ReplyKeyboardBuilder()
    
    # Добавляем кнопки
    builder.add(
        # 
        KeyboardButton(text=f"{translate('keyboard.profile')}"),
        KeyboardButton(text=f"{translate('keyboard.find_lobby')}"),
        KeyboardButton(text=f"{translate('keyboard.stats')}"),
        KeyboardButton(text=f"{translate('keyboard.top')}"),
        KeyboardButton(text=f"{translate('keyboard.history')}"),
        KeyboardButton(text=f"{translate('keyboard.help')}"),
        # KeyboardButton(text="📊 Профиль"), 
        # KeyboardButton(text="🎮 Найти лобби"), 
        # KeyboardButton(text="📈 Статистика"),
        # KeyboardButton(text="🏆 Топ игроков"),
        # KeyboardButton(text="📅 История"),
        # KeyboardButton(text="❓ Помощь")
    )
    builder.adjust(2, 2, 2)
    
    return builder.as_markup(resize_keyboard=True)

def get_game_keyboard():
    """Build the keyboard for registered players. Returns ReplyKeyboardMarkup.

    Собирает клавиатуру для зарегистрированных игроков. Возвращает ReplyKeyboardMarkup.
    """
    builder = ReplyKeyboardBuilder()
    
    builder.add(
        KeyboardButton(text=f"{translate('keyboard.profile')}"),
        KeyboardButton(text=f"{translate('keyboard.find_lobby')}"),
        KeyboardButton(text=f"{translate('keyboard.stats')}"),
        KeyboardButton(text=f"{translate('keyboard.top')}"),
        KeyboardButton(text=f"{translate('keyboard.history')}"),
        KeyboardButton(text=f"{translate('keyboard.help')}"),
        # KeyboardButton(text="🎮 Найти лобби"),
        # KeyboardButton(text="📊 Мой профиль"),
        # KeyboardButton(text="📈 Статистика"),
        # KeyboardButton(text="🏆 Топ Proxima"),
    )
    
    builder.adjust(2, 2)
    return builder.as_markup(resize_keyboard=True)

def get_start_keyboard():
    """Build the keyboard for new players. Returns ReplyKeyboardMarkup.

    Собирает клавиатуру для новых игроков. Возвращает ReplyKeyboardMarkup.
    """
    builder = ReplyKeyboardBuilder()
    
    builder.add(
        
        KeyboardButton(text=f"{translate('keyboard.register')}"),
        KeyboardButton(text=f"{translate('keyboard.help')}"),
        KeyboardButton(text=f"{translate('keyboard.support')}"),
        # KeyboardButton(text="🚀 Начать регистрацию"),
        # KeyboardButton(text="❓ Помощь"),
        # KeyboardButton(text="📞 Поддержка")
    )
    
    builder.adjust(2, 1)
    return builder.as_markup(resize_keyboard=True)