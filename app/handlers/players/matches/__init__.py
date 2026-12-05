# Match feature package.
# Splits the lobby flow and map picking into separate modules and keeps the old imports.
#
# Пакет фичи матчей.
# Лобби и выбор карт лежат в отдельных модулях, старые импорты продолжают работать.

from aiogram import Router

from .lobby import lobby_handler, router as lobby_router
from .map_selection import router as map_selection_router

router = Router(name="matches")
router.include_router(lobby_router)
router.include_router(map_selection_router)

__all__ = ["router", "lobby_handler"]
