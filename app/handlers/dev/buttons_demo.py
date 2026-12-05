# Colored button example.
# Sends one message with all button styles and a disabled button.
#
# Пример цветных кнопок.
# Отправляет одно сообщение со всеми стилями и заблокированной кнопкой.

from aiogram import F, Router
from aiogram.enums import ButtonStyle
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app.common.buttons import btn, inline_keyboard

router = Router(name="dev.buttons")


@router.message(Command("buttons"))
async def show_buttons(message: Message) -> None:
    await message.answer(
        "Цвета кнопок в aiogram 3.34:",
        reply_markup=inline_keyboard(
            [
                [btn("Подробнее", callback_data="btn:details", emoji="🔎", style=ButtonStyle.PRIMARY)],
                [
                    btn("Оплатить", callback_data="btn:pay", emoji="💳", style=ButtonStyle.PRIMARY, disabled=True),
                    btn("Подтвердить", callback_data="btn:confirm", emoji="✅", style=ButtonStyle.SUCCESS),
                ],
                [btn("Удалить", callback_data="btn:delete", emoji="⚠️", style=ButtonStyle.DANGER)],
                [btn("GitHub", url="https://github.com/AnonimPython/Proxima", emoji="🌐")],
            ],
        ),
    )


@router.callback_query(F.data.startswith("btn:"))
async def on_button(callback: CallbackQuery) -> None:
    await callback.answer(f"Нажато: {callback.data}")
