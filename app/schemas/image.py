from datetime import datetime

from models.image import ImageEntityType
from pydantic import BaseModel, ConfigDict, Field


class ImageBase(BaseModel):
    url: str = Field(..., description="Путь к файлу в S3")
    alt_text: str | None = Field(None, description="Альтернативный текст")
    entity_type: ImageEntityType = Field(..., description="Тип сущности")
    entity_id: int = Field(..., description="ID сущности")
    is_primary: bool = Field(False, description="Главное изображение")
    weight: int = Field(0, description="Вес для сортировки")


class ImageCreate(ImageBase):
    uploaded_by: int | None = None
    pass


class ImageUpdate(BaseModel):
    url: str | None = None
    alt_text: str | None = None
    is_primary: bool | None = None
    weight: int | None = None


class ImageResponse(ImageBase):
    id: int
    created_at: datetime
    temp_url: str | None = Field(None, description="Публичный URL файла")
    uploaded_by: int | None

    model_config = ConfigDict(from_attributes=True)


class ImageListResponse(BaseModel):
    images: list[ImageResponse]
    total: int
