from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class GameFileBase(BaseModel):
    """Базовая схема файла игры"""

    game_id: int = Field(..., description="ID игры")
    file_type: str
    filename: str = Field(..., description="Имя файла")
    original_filename: str = Field(..., description="Оригинальное имя файла")


class GameFileCreate(BaseModel):
    """Схема для создания файла (внутреннее использование)"""

    game_id: int
    file_type: str
    filename: str
    original_filename: str
    s3_path: str
    mime_type: str
    file_size: int


class GameFileUpdate(BaseModel):
    """Схема для обновления файла"""

    file_type: str
    filename: str | None = None


class GameFileResponse(BaseModel):
    """Схема ответа с файлом"""

    file_id: int
    game_id: int
    file_type: str
    filename: str
    original_filename: str
    s3_path: str
    mime_type: str
    file_size: int
    created_at: datetime
    updated_at: datetime
    temp_url: str | None = Field(None, description="Временный URL")

    model_config = ConfigDict(from_attributes=True)


class GameFileListResponse(BaseModel):
    """Схема списка файлов"""

    files: list[GameFileResponse]
    total: int = Field(..., description="Общее количество файлов")


class GameFileDownloadResponse(BaseModel):
    """Схема для скачивания файла"""

    file_id: int
    filename: str
    url: str = Field(..., description="Временный URL для скачивания")
    expires_in: int = Field(..., description="Время жизни URL в секундах")
    file_size: int
    mime_type: str
