from pydantic import BaseModel
from schemas.games.game import GameWithCategoriesAndTagsResponse


class FavoriteAddResponse(BaseModel):
    """Ответ при добавлении в избранное"""

    game_id: int
    message: str


class FavoriteRemoveResponse(BaseModel):
    """Ответ при удалении из избранного"""

    game_id: int
    message: str


class FavoriteCheckResponse(BaseModel):
    """Ответ при проверке статуса избранного"""

    game_id: int
    is_favorite: bool


class FavoriteListResponse(BaseModel):
    """Список избранных игр"""

    games: list[GameWithCategoriesAndTagsResponse]
    total: int
    page: int = 1
    page_size: int = 20
    total_pages: int = 1
