from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class MessageBase(BaseModel):
    role: str = Field(..., description="user or assistant")
    content: str = Field(..., min_length=1)


class MessageCreate(MessageBase):
    pass


class MessageResponse(MessageBase):
    id: int
    session_id: int
    timestamp: datetime

    class Config:
        from_attributes = True


class AIResponseBase(BaseModel):
    model_name: str | None = None
    tokens_used: int | None = None
    latency_ms: int | None = None


class AIResponseCreate(AIResponseBase):
    session_id: int


class AIResponseResponse(AIResponseBase):
    id: int
    session_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class UserSessionBase(BaseModel):
    pass


class UserSessionCreate(UserSessionBase):
    user_id: int


class UserSessionResponse(BaseModel):
    id: int
    user_id: int
    started_at: datetime
    ended_at: datetime | None = None
    is_active: bool
    messages: list[MessageResponse] = []

    class Config:
        from_attributes = True


class UserSessionWithMetrics(UserSessionResponse):
    ai_responses: list[AIResponseResponse] = []


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    session_id: int | None = None

    # Режим работы — выбирается кнопками в UI
    # recommend  — подбор игры по описанию (default)
    # rules      — вопрос по правилам конкретной игры
    # first_move — объяснение первого хода конкретной игры
    mode: Literal["recommend", "rules", "first_move"] = "recommend"

    # Обязателен для режимов rules и first_move
    game_id: int | None = Field(
        default=None,
        description="ID игры. Обязателен для режимов rules и first_move.",
    )

    @model_validator(mode="after")
    def validate_game_id_for_rules(self) -> "ChatRequest":
        if self.mode in ("rules", "first_move") and self.game_id is None:
            raise ValueError(f"game_id обязателен для режима '{self.mode}'")
        return self


class ChatResponse(BaseModel):
    session_id: int
    user_message: MessageResponse
    assistant_message: MessageResponse
    ai_metrics: AIResponseResponse | None = None


class SessionListResponse(BaseModel):
    id: int
    started_at: datetime
    ended_at: datetime | None = None
    is_active: bool
    message_count: int = 0

    class Config:
        from_attributes = True
