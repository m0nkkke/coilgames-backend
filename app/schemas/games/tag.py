from pydantic import BaseModel, ConfigDict, Field


# Base schemas
class TagBase(BaseModel):
    """Базовая схема тега"""

    name: str = Field(..., min_length=1, max_length=200, description="Название тега")


# Create schemas
class TagCreate(TagBase):
    """Схема создания тега"""

    pass


class TagUpdate(BaseModel):
    """Схема обновления тега"""

    name: str | None = Field(None, min_length=1, max_length=200)


# Response schemas
class TagResponse(TagBase):
    """Схема ответа тега"""

    id: int
    slug: str | None

    model_config = ConfigDict(from_attributes=True)


class TagListResponse(BaseModel):
    """Схема списка тегов"""

    tags: list[TagResponse]
    total: int
