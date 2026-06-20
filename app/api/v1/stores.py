from typing import Annotated

from api.dependencies.auth.user_role import require_admin
from core.config import settings
from core.exceptions import NotFoundException
from crud.store import store_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, Query, status
from schemas.store import StoreCreate, StoreListResponse, StoreResponse, StoreShortResponse, StoreUpdate
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(
    prefix=settings.api.v1.stores,
    tags=["stores"],
)


@router.post(
    "/",
    response_model=StoreResponse,
    dependencies=[Depends(require_admin)],
    status_code=status.HTTP_201_CREATED,
    summary="Создать магазин",
)
async def create_store(
    data: StoreCreate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Создать новый магазин"""
    store = await store_crud.create(db, data)
    return store


@router.get("/", response_model=StoreListResponse, summary="Получить список магазинов")
async def get_stores(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    city: str | None = Query(None, description="Фильтр по городу"),
    is_active: bool | None = Query(None, description="Только активные"),
    is_pickup_available: bool | None = Query(None, description="Доступен самовывоз"),
):
    """Получить список магазинов с фильтрами"""
    stores, total = await store_crud.get_all(db, skip, limit, city, is_active, is_pickup_available)
    return StoreListResponse(stores=stores, total=total)


@router.get("/active", response_model=list[StoreShortResponse], summary="Получить активные магазины")
async def get_active_stores(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    city: str | None = Query(None, description="Фильтр по городу"),
):
    """Получить активные магазины с доступным самовывозом"""
    stores = await store_crud.get_active_stores(db, city)
    return stores


@router.get("/cities", response_model=list[str], summary="Получить список городов")
async def get_cities(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить список городов с магазинами"""
    cities = await store_crud.get_cities(db)
    return cities


@router.get("/{store_id}", response_model=StoreResponse, summary="Получить магазин")
async def get_store(
    store_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить магазин по ID"""
    store = await store_crud.get(db, store_id)
    if not store:
        raise NotFoundException(f"Магазин с ID {store_id} не найден")
    return store


@router.get("/slug/{slug}", response_model=StoreResponse, summary="Получить магазин по slug")
async def get_store_by_slug(
    slug: str,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить магазин по slug"""
    store = await store_crud.get_by_slug(db, slug)
    if not store:
        raise NotFoundException(f"Магазин со slug '{slug}' не найден")
    return store


@router.put("/{store_id}", response_model=StoreResponse, dependencies=[Depends(require_admin)], summary="Обновить магазин")
async def update_store(
    store_id: int,
    data: StoreUpdate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Обновить магазин"""
    return await store_crud.update(db, store_id, data)


@router.delete(
    "/{store_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)], summary="Удалить магазин"
)
async def delete_store(
    store_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Удалить магазин"""
    await store_crud.delete(db, store_id)
    return None
