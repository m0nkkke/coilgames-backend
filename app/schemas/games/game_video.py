from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# Base schemas
class GameVideoBase(BaseModel):
    """Базовая схема видео игры"""

    title: str | None = Field(None, max_length=300, description="Название видео")
    video_url: str = Field(..., description="URL видео")
    video_platform: str | None = Field(None, max_length=50, description="Платформа (youtube, vimeo)")
    thumbnail_url: str | None = Field(None, description="URL превью")
    duration: int | None = Field(None, gt=0, description="Длительность в секундах")


# Create schemas
class GameVideoCreate(GameVideoBase):
    """Схема создания видео"""

    game_id: int = Field(..., gt=0, description="ID игры")


class GameVideoUpdate(BaseModel):
    """Схема обновления видео"""

    title: str | None = Field(None, max_length=300)
    video_url: str | None = None
    video_platform: str | None = Field(None, max_length=50)
    thumbnail_url: str | None = None
    duration: int | None = Field(None, gt=0)


# Response schemas
class GameVideoResponse(GameVideoBase):
    """Схема ответа видео"""

    video_id: int
    game_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GameVideoListResponse(BaseModel):
    """Схема списка видео"""

    videos: list[GameVideoResponse]
    total: int
