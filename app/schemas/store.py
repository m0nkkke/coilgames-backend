from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# Base schemas
class StoreBase(BaseModel):
    """Базовая схема магазина"""

    name: str = Field(..., min_length=1, max_length=255, description="Название магазина")
    city: str = Field(..., min_length=1, max_length=100, description="Город")
    address: str = Field(..., min_length=1, max_length=500, description="Адрес")
    postal_code: str | None = Field(None, max_length=20, description="Почтовый индекс")

    latitude: float | None = Field(None, description="Широта")
    longitude: float | None = Field(None, description="Долгота")

    phone: str | None = Field(None, max_length=50, description="Телефон")
    email: EmailStr | None = Field(None, description="Email")

    description: str | None = Field(None, description="Описание магазина")
    pickup_instructions: str | None = Field(None, description="Инструкции по самовывозу")

    working_hours: dict = Field(default_factory=dict, description="Время работы")

    is_active: bool = Field(default=True, description="Активен")
    is_pickup_available: bool = Field(default=True, description="Доступен самовывоз")

    store_metadata: dict = Field(default_factory=dict, description="Метаданные")


# Create schemas
class StoreCreate(StoreBase):
    """Схема создания магазина"""

    pass


class StoreUpdate(BaseModel):
    """Схема обновления магазина"""

    name: str | None = Field(None, min_length=1, max_length=255)
    city: str | None = Field(None, min_length=1, max_length=100)
    address: str | None = Field(None, min_length=1, max_length=500)
    postal_code: str | None = Field(None, max_length=20)

    latitude: float | None = None
    longitude: float | None = None

    phone: str | None = Field(None, max_length=50)
    email: EmailStr | None = None

    description: str | None = None
    pickup_instructions: str | None = None

    working_hours: dict | None = None

    is_active: bool | None = None
    is_pickup_available: bool | None = None

    store_metadata: dict | None = None


# Response schemas
class StoreResponse(StoreBase):
    """Схема ответа магазина"""

    id: int
    slug: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StoreListResponse(BaseModel):
    """Схема списка магазинов"""

    stores: list[StoreResponse]
    total: int


class StoreShortResponse(BaseModel):
    """Краткая информация о магазине для выбора"""

    id: int
    name: str
    city: str
    address: str
    phone: str | None
    is_pickup_available: bool

    model_config = ConfigDict(from_attributes=True)
