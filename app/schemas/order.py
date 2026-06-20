from datetime import datetime
from decimal import Decimal

from models.order import OrderStatus
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from schemas.store import StoreShortResponse


# OrderItem schemas
class OrderItemResponse(BaseModel):
    """Схема товара в заказе"""

    id: int
    order_id: int
    game_id: int
    game_title: str
    game_sku: str | None
    quantity: int
    price: Decimal
    subtotal: Decimal

    model_config = ConfigDict(from_attributes=True)


# Order schemas
class OrderCreate(BaseModel):
    """Схема создания заказа"""

    store_id: int = Field(..., gt=0, description="ID магазина для самовывоза")
    customer_name: str = Field(..., min_length=2, max_length=200, description="Имя покупателя")
    customer_phone: str = Field(..., min_length=10, max_length=50, description="Телефон покупателя")
    customer_email: EmailStr | None = Field(None, description="Email покупателя")
    customer_comment: str | None = Field(None, max_length=1000, description="Комментарий к заказу")
    apply_level_discount: bool = Field(False, description="Применить скидку уровня (1 раз в месяц)")


class OrderUpdateStatus(BaseModel):
    """Схема обновления статуса заказа"""

    status: OrderStatus = Field(..., description="Новый статус")
    admin_comment: str | None = Field(None, description="Комментарий администратора")


class OrderResponse(BaseModel):
    """Схема ответа заказа"""

    id: int
    order_number: str
    user_id: int | None
    store_id: int
    status: OrderStatus

    subtotal: Decimal
    total_amount: Decimal

    customer_name: str
    customer_phone: str
    customer_email: str | None
    customer_comment: str | None
    admin_comment: str | None

    created_at: datetime
    updated_at: datetime
    confirmed_at: datetime | None
    ready_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None

    model_config = ConfigDict(from_attributes=True)
    discount_percent: Decimal | None = None
    discount_amount: Decimal | None = None


class OrderWithItemsResponse(OrderResponse):
    """Схема заказа с товарами"""

    items: list[OrderItemResponse] = []
    total_items: int

    model_config = ConfigDict(from_attributes=True)


class OrderDetailResponse(OrderWithItemsResponse):
    """Детальная схема заказа с магазином"""

    store: StoreShortResponse

    model_config = ConfigDict(from_attributes=True)


class OrderListResponse(BaseModel):
    """Схема списка заказов"""

    orders: list[OrderResponse]
    total: int
    page: int = 1
    page_size: int = 20


class OrderStatusStats(BaseModel):
    """Статистика по статусам заказов"""

    pending: int = 0
    confirmed: int = 0
    ready: int = 0
    completed: int = 0
    cancelled: int = 0
    total: int = 0


class DiscountPreviewResponse(BaseModel):
    """Предпросмотр скидки перед оформлением заказа"""

    available: bool
    discount_percent: Decimal
    discount_amount: Decimal  # при subtotal из запроса
    total_after_discount: Decimal
    tier_name: str
    reason: str | None = None  # если available=False — причина


class NextTierInfo(BaseModel):
    name: str
    min_level: int
    discount_percent: Decimal


class LevelInfoResponse(BaseModel):
    """Информация об уровне пользователя"""

    level: int
    total_xp: int
    xp_to_next_level: int
    tier_name: str
    discount_percent: Decimal
    discount_available: bool
    discount_used_at: datetime | None = None
    next_tier: NextTierInfo | None = None
