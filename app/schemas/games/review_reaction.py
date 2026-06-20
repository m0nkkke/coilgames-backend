from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# Base schemas
class ReviewReactionBase(BaseModel):
    """Базовая схема реакции на отзыв"""

    is_like: bool = Field(..., description="True - лайк, False - дизлайк")


# Create schemas
class ReviewReactionCreate(ReviewReactionBase):
    """Схема создания реакции"""

    review_id: int = Field(..., gt=0, description="ID отзыва")


class ReviewReactionUpdate(BaseModel):
    """Схема обновления реакции (изменение лайка на дизлайк и наоборот)"""

    is_like: bool = Field(..., description="True - лайк, False - дизлайк")


# Response schemas
class ReviewReactionResponse(ReviewReactionBase):
    """Схема ответа реакции"""

    reaction_id: int
    review_id: int
    user_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReviewReactionStats(BaseModel):
    """Статистика реакций на отзыв"""

    review_id: int
    likes_count: int = 0
    dislikes_count: int = 0
    user_reaction: bool | None = None  # True - like, False - dislike, None - нет реакции
