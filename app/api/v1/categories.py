from typing import Annotated

from api.dependencies.auth.user_role import require_moderator
from core.config import settings
from core.exceptions import BusinessValidationException, NotFoundException
from crud.games.category import category_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, Query, status
from schemas.games.category import (
    CategoryCreate,
    CategoryListResponse,
    CategoryResponse,
    CategoryTreeResponse,
    CategoryUpdate,
    CategoryWithChildrenResponse,
)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix=f"{settings.api.v1.games}/categories", tags=["categories"])


@router.post(
    "/",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    # dependencies=[Depends(require_moderator)],
    summary="Создать категорию",
)
async def create_category(
    data: CategoryCreate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Создать новую категорию"""
    # Проверяем существование родительской категории
    if data.parent_id:
        parent = await category_crud.get(db, data.parent_id)
        if not parent:
            raise NotFoundException(f"Для этой подкатегории не найдена категория с ID {data.parent_id}")

    category = await category_crud.create(db, data)
    return category


@router.get("/", response_model=CategoryListResponse, summary="Получить список категорий")
async def get_categories(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    parent_id: int | None = Query(None, description="Фильтр по родительской категории"),
):
    """Получить список категорий с пагинацией"""
    categories, total = await category_crud.get_all(db, skip, limit, parent_id)
    return CategoryListResponse(categories=categories, total=total)


@router.get("/root", response_model=list[CategoryResponse], summary="Получить корневые категории")
async def get_root_categories(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить все корневые категории (без родителя)"""
    categories = await category_crud.get_root_categories(db)
    return categories


@router.get("/tree", response_model=list[CategoryTreeResponse], summary="Получить дерево категорий")
async def get_category_tree(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    parent_id: int | None = Query(None, description="ID родительской категории"),
):
    """Получить дерево категорий (рекурсивно)"""
    tree = await category_crud.get_category_tree(db, parent_id)
    return tree


@router.get("/with-counts", response_model=list[dict], summary="Получить категории с количеством игр")
async def get_categories_with_game_counts(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    parent_id: int | None = Query(None, description="Фильтр по родительской категории"),
):
    """Получить все категории с количеством игр в каждой"""
    categories_with_counts = await category_crud.get_all_with_game_counts(db, parent_id)

    return [
        {"id": category.id, "name": category.name, "slug": category.slug, "parent_id": category.parent_id, "game_count": count}
        for category, count in categories_with_counts
    ]


@router.get("/{category_id}", response_model=CategoryWithChildrenResponse, summary="Получить категорию")
async def get_category(
    category_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить категорию по ID с дочерними категориями"""
    category = await category_crud.get_with_children(db, category_id)
    if not category:
        raise NotFoundException(f"Категория с ID {category_id} не найдена")
    return category


@router.get("/slug/{slug}", response_model=CategoryResponse, summary="Получить категорию по slug")
async def get_category_by_slug(
    slug: str,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить категорию по slug"""
    category = await category_crud.get_by_slug(db, slug)
    if not category:
        raise NotFoundException(f"Категория '{slug}' не найдена")
    return category


@router.get("/{category_id}/game-count", response_model=dict, summary="Получить категорию с количеством игр")
async def get_category_with_game_count(
    category_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить категорию с количеством игр"""
    category, game_count = await category_crud.get_category_with_game_count(db, category_id)
    if not category:
        raise NotFoundException(f"Категория с ID {category_id} не найдена")

    return {
        "id": category.id,
        "name": category.name,
        "slug": category.slug,
        "parent_id": category.parent_id,
        "game_count": game_count,
    }


@router.put(
    "/{category_id}", response_model=CategoryResponse, dependencies=[Depends(require_moderator)], summary="Обновить категорию"
)
async def update_category(
    category_id: int,
    data: CategoryUpdate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Обновить категорию"""
    # Проверяем существование родительской категории
    if data.parent_id:
        parent = await category_crud.get(db, data.parent_id)
        if not parent:
            raise NotFoundException(f"Родительская категория с ID {data.parent_id} не найдена")
        if data.parent_id == category_id:
            raise BusinessValidationException("Категория не может быть родителем самой себя")

    return await category_crud.update(db, category_id, data)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_moderator)],
    summary="Удалить категорию",
)
async def delete_category(
    category_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Удалить категорию"""
    return await category_crud.delete(db, category_id)
