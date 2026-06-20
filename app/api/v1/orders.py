from decimal import Decimal
from typing import Annotated

from api.dependencies.auth.user_role import require_admin
from api.dependencies.cart_session import get_current_user_id, get_session_id
from core.auth.fastapi_users import current_user
from core.config import settings
from core.exceptions import ForbiddenException, NotFoundException
from crud.cart import cart_crud
from crud.order import order_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from models.order import OrderStatus
from models.user import User
from schemas.order import (
    DiscountPreviewResponse,
    OrderCreate,
    OrderDetailResponse,
    OrderListResponse,
    OrderResponse,
    OrderStatusStats,
    OrderUpdateStatus,
)
from services.level_service import get_tier, is_discount_available
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(
    prefix=settings.api.v1.orders,
    tags=["orders"],
)


@router.get("/discount-preview", response_model=DiscountPreviewResponse, summary="Предпросмотр скидки уровня")
async def discount_preview(
    subtotal: Decimal = Query(..., gt=0, description="Сумма заказа"),
    user: User = Depends(current_user),
):
    """
    Показать, какая скидка будет применена к заказу.

    Вызывать перед оформлением, чтобы отобразить пользователю
    выгоду от применения скидки уровня.
    """
    tier = get_tier(user.level)

    if tier.discount_percent == 0:
        return DiscountPreviewResponse(
            available=False,
            discount_percent=Decimal("0"),
            discount_amount=Decimal("0"),
            total_after_discount=subtotal,
            tier_name=tier.name,
            reason="На вашем уровне скидка не предусмотрена (нужен 5+ уровень)",
        )

    if not is_discount_available(user.discount_used_at):
        return DiscountPreviewResponse(
            available=False,
            discount_percent=tier.discount_percent,
            discount_amount=Decimal("0"),
            total_after_discount=subtotal,
            tier_name=tier.name,
            reason="Скидка уровня уже использована в этом месяце",
        )

    from services.level_service import calculate_discount

    discount_amount = calculate_discount(subtotal, tier.discount_percent)

    return DiscountPreviewResponse(
        available=True,
        discount_percent=tier.discount_percent,
        discount_amount=discount_amount,
        total_after_discount=subtotal - discount_amount,
        tier_name=tier.name,
    )


@router.post("/", response_model=OrderDetailResponse, status_code=status.HTTP_201_CREATED, summary="Создать заказ")
async def create_order(
    data: OrderCreate,
    request: Request,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user_id: int | None = Depends(get_current_user_id),
    session_id: str = Depends(get_session_id),
):
    """
    Создать заказ из корзины

    - Проверяет наличие товаров В ВЫБРАННОМ МАГАЗИНЕ
    - Резервирует товар на складе конкретного магазина
    - Генерирует уникальный номер заказа
    - Очищает корзину
    """
    # Получаем корзину
    cart = await cart_crud.get_or_create_cart(db, user_id, session_id)

    # Проверяем корзину С УЧЕТОМ КОНКРЕТНОГО МАГАЗИНА
    is_valid, errors = await cart_crud.validate_cart(
        db,
        cart.id,
        store_id=data.store_id,  # ← Проверяем наличие в выбранном магазине!
    )
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail={"Сообщение": "Валидация корзины не удалась", "ошибки": errors}
        )

    order = await order_crud.create_from_cart(db, cart.id, data, user_id)

    return order


@router.get("/", response_model=OrderListResponse, dependencies=[Depends(require_admin)], summary="Получить список заказов")
async def get_orders(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: OrderStatus | None = Query(None, description="Фильтр по статусу"),
    store_id: int | None = Query(None, description="Фильтр по магазину"),
):
    """Получить список всех заказов (для администратора)"""
    orders, total = await order_crud.get_all(db, skip, limit, status, store_id)

    return OrderListResponse(orders=orders, total=total, page=skip // limit + 1, page_size=limit)


@router.get("/my", response_model=OrderListResponse, summary="Получить мои заказы")
async def get_my_orders(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    order_status: OrderStatus | None = Query(None, description="Фильтр по статусу"),
    user_id: int = Depends(get_current_user_id),
):
    """Получить заказы текущего пользователя"""
    if not user_id:
        raise HTTPException(status_code=401, detail="Требуется авторизация")

    orders, total = await order_crud.get_by_user(db, user_id, skip, limit, order_status)

    return OrderListResponse(orders=orders, total=total, page=skip // limit + 1, page_size=limit)


@router.get(
    "/stats", response_model=OrderStatusStats, dependencies=[Depends(require_admin)], summary="Получить статистику по заказам"
)
async def get_order_stats(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    store_id: int | None = Query(None, description="Фильтр по магазину"),
):
    """Получить статистику по статусам заказов"""
    stats = await order_crud.get_status_stats(db, store_id)
    return OrderStatusStats(**stats)


@router.get("/{order_id}", response_model=OrderDetailResponse, summary="Получить заказ")
async def get_order(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    order_id: int,
    user_id: int | None = Depends(get_current_user_id),
):
    """Получить детальную информацию о заказе"""
    order = await order_crud.get(db, order_id)
    if not order:
        raise NotFoundException(f"Заказ с ID {order_id} не найден")
    if user_id and order.user_id and order.user_id != user_id:
        raise ForbiddenException("Доступ запрещён")

    return order


@router.get("/number/{order_number}", response_model=OrderDetailResponse, summary="Получить заказ по номеру")
async def get_order_by_number(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    order_number: str,
):
    """
    Получить заказ по номеру

    Этот эндпоинт доступен без авторизации для поиска заказа в магазине
    """
    order = await order_crud.get_by_order_number(db, order_number)
    if not order:
        raise NotFoundException(f"Заказ с номером '{order_number}' не найден")

    return order


@router.patch(
    "/{order_id}/status", response_model=OrderResponse, dependencies=[Depends(require_admin)], summary="Обновить статус заказа"
)
async def update_order_status(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    order_id: int,
    data: OrderUpdateStatus,
):
    """
    Обновить статус заказа (только для администратора)

    Доступные переходы:
    - pending → confirmed
    - confirmed → ready
    - ready → completed
    - any → cancelled
    """
    return await order_crud.update_status(db, order_id, data)


@router.post(
    "/{order_id}/confirm", dependencies=[Depends(require_admin)], response_model=OrderResponse, summary="Подтвердить заказ"
)
async def confirm_order(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    order_id: int,
    admin_comment: str | None = None,
):
    """Подтвердить заказ (администратор)"""
    return await order_crud.update_status(
        db, order_id, OrderUpdateStatus(status=OrderStatus.CONFIRMED, admin_comment=admin_comment)
    )


@router.post(
    "/{order_id}/ready", dependencies=[Depends(require_admin)], response_model=OrderResponse, summary="Отметить заказ готовым"
)
async def mark_order_ready(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    order_id: int,
    admin_comment: str | None = None,
):
    """Отметить заказ готовым к выдаче (администратор)"""
    return await order_crud.update_status(db, order_id, OrderUpdateStatus(status=OrderStatus.READY, admin_comment=admin_comment))


@router.post(
    "/{order_id}/complete", dependencies=[Depends(require_admin)], response_model=OrderResponse, summary="Завершить заказ"
)
async def complete_order(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    order_id: int,
    admin_comment: str | None = None,
):
    """Завершить заказ (выдан и оплачен)"""
    return await order_crud.update_status(
        db, order_id, OrderUpdateStatus(status=OrderStatus.COMPLETED, admin_comment=admin_comment)
    )


@router.post("/{order_id}/cancel", dependencies=[Depends(require_admin)], response_model=OrderResponse, summary="Отменить заказ")
async def cancel_order(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    order_id: int,
    admin_comment: str | None = None,
):
    """
    Отменить заказ

    Товары автоматически возвращаются на склад
    """
    return await order_crud.cancel(db, order_id, admin_comment)
