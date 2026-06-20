from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# Base schemas
class GameQuestionBase(BaseModel):
    """Базовая схема вопроса"""

    content: str | None = Field(None, description="Текст вопроса/ответа")
    content_type: str | None = Field(None, max_length=100, description="question или answer")
    author_name: str | None = Field(None, max_length=200, description="Имя автора")


# Create schemas
class GameQuestionCreate(BaseModel):
    """Схема создания вопроса"""

    game_id: int = Field(..., gt=0, description="ID игры")
    parent_id: int | None = Field(None, gt=0, description="ID родительского вопроса (для ответов)")
    content: str | None = Field(None, description="Текст вопроса/ответа")


class GameQuestionUpdate(BaseModel):
    """Схема обновления вопроса"""

    content: str | None = None


class GameQuestionModerate(BaseModel):
    """Схема модерации вопроса"""

    is_published: bool = Field(..., description="Опубликован ли вопрос")
    is_official: bool = Field(default=False, description="Официальный ответ")


# Response schemas
class GameQuestionResponse(GameQuestionBase):
    """Схема ответа вопроса"""

    question_id: int
    game_id: int
    parent_id: int | None
    user_id: int | None
    user_image: str | None = None
    is_published: bool
    is_official: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GameQuestionWithRepliesResponse(GameQuestionResponse):
    """Схема вопроса с ответами (рекурсивная)"""

    replies: list["GameQuestionWithRepliesResponse"] = []

    model_config = ConfigDict(from_attributes=True)


class GameQuestionListResponse(BaseModel):
    """Схема списка вопросов"""

    questions: list[GameQuestionResponse]
    total: int


class GameQuestionTreeResponse(BaseModel):
    """Схема дерева вопросов и ответов"""

    questions: list[GameQuestionWithRepliesResponse]
    total: int
