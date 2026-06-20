from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from schemas.games.review_reaction import ReviewReactionStats
from schemas.image import ImageResponse


# Base schemas
class GameReviewBase(BaseModel):
    """Базовая схема отзыва"""

    rating: int | None = Field(None, ge=1, le=5, description="Рейтинг 1-5")
    title: str | None = Field(None, max_length=300, description="Заголовок отзыва")
    content: str | None = Field(None, description="Текст отзыва")
    author_name: str | None = Field(None, max_length=200, description="Имя автора")


# Create schemas
class GameReviewCreate(BaseModel):
    """Схема создания отзыва"""

    game_id: int = Field(..., gt=0)
    rating: int | None = Field(None, ge=1, le=5)
    title: str | None = Field(None, max_length=300)
    content: str | None = None


class GameReviewUpdate(BaseModel):
    """Схема обновления отзыва"""

    rating: int | None = Field(None, ge=1, le=5)
    title: str | None = Field(None, max_length=300)
    content: str | None = None


class GameReviewModerate(BaseModel):
    """Схема модерации отзыва"""

    is_approved: bool = Field(..., description="Одобрен ли отзыв")


# Response schemas
class GameReviewResponse(GameReviewBase):
    """Схема ответа отзыва"""

    review_id: int
    game_id: int
    user_id: int | None
    is_approved: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GameReviewWithReactionsResponse(GameReviewResponse):
    """Схема отзыва с реакциями"""

    reaction_stats: ReviewReactionStats | None = None
    user_image: str | None = None

    model_config = ConfigDict(from_attributes=True)


class GameReviewWithImagesResponse(GameReviewWithReactionsResponse):
    """Схема отзыва с изображениями и реакциями"""

    images: list[ImageResponse] = []

    model_config = ConfigDict(from_attributes=True)


class GameReviewListResponse(BaseModel):
    reviews: list[GameReviewWithImagesResponse]
    total: int
    average_rating: float = 0.0
