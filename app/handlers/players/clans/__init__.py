# Clan feature package.
# Splits the menu, creation, invites and membership flows into separate modules.
#
# Пакет фичи кланов.
# Меню, создание, приглашения и управление составом лежат в отдельных модулях.

from aiogram import Router

from .create import router as create_router
from .invite import router as invite_router
from .membership import router as membership_router
from .menu import router as menu_router

router = Router(name="clans")
router.include_router(menu_router)
router.include_router(create_router)
router.include_router(invite_router)
router.include_router(membership_router)

__all__ = ["router"]
