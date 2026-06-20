from core.config import settings
from fastapi import APIRouter

from .auth import router as auth_router
from .cart import router as carts_router
from .categories import router as categories_router
from .chat import router as chat_router
from .favorites import router as favorites_router
from .game_files import router as gamefiles_router
from .game_questions import router as gamequestions_router
from .game_reviews import router as review_router
from .game_stock import router as gamestocks_router
from .game_videos import router as gamevideos_router
from .games import router as game_router
from .images import router as images_router
from .orders import router as orders_router
from .review_reactions import router as reviewreactions_router
from .stores import router as stores_router
from .tags import router as tags_router
from .users import router as users_router

router = APIRouter(
    prefix=settings.api.v1.prefix,
)

router.include_router(auth_router)
router.include_router(users_router)
router.include_router(favorites_router)
router.include_router(chat_router)
router.include_router(images_router)
router.include_router(game_router)
router.include_router(gamestocks_router)
router.include_router(categories_router)
router.include_router(tags_router)
router.include_router(gamefiles_router)
router.include_router(gamequestions_router)
router.include_router(gamevideos_router)
router.include_router(review_router)
router.include_router(reviewreactions_router)
router.include_router(stores_router)
router.include_router(carts_router)
router.include_router(orders_router)
