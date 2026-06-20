from pydantic import BaseModel, ConfigDict, Field


# Base schemas
class CategoryBase(BaseModel):
    """Базовая схема категории"""

    name: str = Field(..., min_length=1, max_length=255, description="Название категории")
    parent_id: int | None = Field(None, gt=0, description="ID родительской категории")


# Create schemas
class CategoryCreate(CategoryBase):
    """Схема создания категории"""

    pass


class CategoryUpdate(BaseModel):
    """Схема обновления категории"""

    name: str | None = Field(None, min_length=1, max_length=255)
    parent_id: int | None = Field(None, gt=0)


# Response schemas
class CategoryResponse(CategoryBase):
    """Схема ответа категории"""

    id: int
    slug: str | None

    model_config = ConfigDict(from_attributes=True)


class CategoryWithChildrenResponse(CategoryResponse):
    """Схема категории с дочерними категориями"""

    children: list["CategoryResponse"] = []

    model_config = ConfigDict(from_attributes=True)


class CategoryTreeResponse(CategoryResponse):
    """Схема дерева категорий (рекурсивная)"""

    children: list["CategoryTreeResponse"] = []

    model_config = ConfigDict(from_attributes=True)


class CategoryListResponse(BaseModel):
    """Схема списка категорий"""

    categories: list[CategoryResponse]
    total: int
