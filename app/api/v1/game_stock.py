from typing import Annotated

from api.dependencies.auth.user_role import require_moderator
from core.config import settings
from core.exceptions import BusinessValidationException, NotFoundException
from crud.games.game import game_crud
from crud.games.game_stock import game_stock_crud
from crud.store import store_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, Query, status
from schemas.games.game_stock import (
    GameStockAdjust,
    GameStockListResponse,
    GameStockResponse,
)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix=f"{settings.api.v1.games}/stocks", tags=["stocks"])


@router.get("/game/{game_id}", response_model=GameStockListResponse, summary="Получить остатки игры по магазинам")
async def get_game_stocks(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    game_id: int,
):
    """Получить остатки конкретной игры по всем магазинам"""
    # Проверяем существование игры
    game = await game_crud.get(db, game_id)
    if not game:
        raise NotFoundException(f"Игра с ID {game_id} не найдена")

    stocks = await game_stock_crud.get_by_game(db, game_id)

    total_quantity = sum(s.quantity for s in stocks)
    total_available = sum(s.available for s in stocks)

    return GameStockListResponse(stocks=stocks, total_quantity=total_quantity, total_available=total_available)


@router.get("/store/{store_id}", response_model=list[GameStockResponse], summary="Получить остатки магазина")
async def get_store_stocks(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    store_id: int,
    only_available: bool = Query(True, description="Только доступные товары"),
):
    """Получить остатки всех игр в конкретном магазине"""
    # Проверяем существование магазина
    store = await store_crud.get(db, store_id)
    if not store:
        raise NotFoundException(f"Магазин с ID {store_id} не найдена")

    stocks = await game_stock_crud.get_by_store(db, store_id, only_available)
    return stocks


@router.post(
    "/add",
    response_model=GameStockResponse,
    status_code=status.HTTP_201_CREATED,
    # dependencies=[Depends(require_moderator)],
    summary="Добавить товар на склад (приход)",
)
async def add_stock(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    game_id: int = Query(..., gt=0),
    store_id: int = Query(..., gt=0),
    quantity: int = Query(..., gt=0),
):
    """
    Добавить товар на склад магазина (приход товара)

    Используется при:
    - Поступлении новой партии
    - Возврате товара от клиента
    - Инвентаризации
    """
    # Проверяем существование игры и магазина
    game = await game_crud.get(db, game_id)
    if not game:
        raise NotFoundException(f"Игра с ID {game_id} не найдена")
    store = await store_crud.get(db, store_id)
    if not store:
        raise NotFoundException(f"Магазин с ID {store_id} не найден")

    stock = await game_stock_crud.add_stock(db, game_id, store_id, quantity)
    return stock


@router.put(
    "/{game_id}/{store_id}",
    response_model=GameStockResponse,
    dependencies=[Depends(require_moderator)],
    summary="Установить точное количество",
)
async def set_stock(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    game_id: int,
    store_id: int,
    quantity: int = Query(..., ge=0),
):
    """
    Установить точное количество товара (инвентаризация)

    ВНИМАНИЕ: Перезаписывает текущее количество
    """
    stock = await game_stock_crud.get_or_create(db, game_id, store_id)
    stock.quantity = quantity

    await db.commit()
    await db.refresh(stock)

    return stock


@router.post(
    "/adjust", response_model=GameStockResponse, dependencies=[Depends(require_moderator)], summary="Корректировать остаток"
)
async def adjust_stock(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    game_id: int = Query(..., gt=0),
    store_id: int = Query(..., gt=0),
    data: GameStockAdjust = None,
):
    """
    Корректировать остаток (+/- количество)

    Примеры:
    - quantity_change: 10 → добавить 10 штук
    - quantity_change: -5 → списать 5 штук
    """
    stock = await game_stock_crud.get_or_create(db, game_id, store_id)

    new_quantity = stock.quantity + data.quantity_change
    if new_quantity < 0:
        raise BusinessValidationException("Корректировка невозможна: итоговое количество было бы отрицательным")

    stock.quantity = new_quantity

    # TODO: Логирование корректировки (reason)

    await db.commit()
    await db.refresh(stock)

    return stock


@router.delete(
    "/{game_id}/{store_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_moderator)],
    summary="Удалить запись об остатке",
)
async def delete_stock(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    game_id: int,
    store_id: int,
):
    """
    Удалить запись об остатке

    ВНИМАНИЕ: Используйте только если товар больше не будет в этом магазине
    """
    stock = await game_stock_crud.get_or_create(db, game_id, store_id)

    if stock.reserved > 0:
        raise BusinessValidationException(f"Нельзя удалить остаток с активными резервациями ({stock.reserved} ед.)")

    await db.delete(stock)
    await db.commit()

    return None
