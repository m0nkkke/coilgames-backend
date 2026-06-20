from typing import Annotated

from core.auth.fastapi_users import current_user
from core.config import settings
from crud.games.favorite import favorite_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, Query, status
from models.user import User
from schemas.games.favorite import (
    FavoriteAddResponse,
    FavoriteCheckResponse,
    FavoriteListResponse,
    FavoriteRemoveResponse,
)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(
    prefix=settings.api.v1.favorites,
    tags=["favorites"],
)


@router.get(
    "/",
    response_model=FavoriteListResponse,
    summary="Получить избранные игры",
)
async def get_favorites(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """Получить список избранных игр текущего пользователя"""
    skip = (page - 1) * page_size
    games, total = await favorite_crud.get_favorites(db, user.id, skip, page_size)
    total_pages = (total + page_size - 1) // page_size

    return FavoriteListResponse(
        games=games,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post(
    "/{game_id}",
    response_model=FavoriteAddResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить игру в избранное",
)
async def add_to_favorites(
    game_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Добавить игру в избранное текущего пользователя"""
    await favorite_crud.add_to_favorites(db, user.id, game_id)
    return FavoriteAddResponse(game_id=game_id, message="Игра добавлена в избранное!")


@router.delete(
    "/{game_id}",
    response_model=FavoriteRemoveResponse,
    summary="Удалить игру из избранного",
)
async def remove_from_favorites(
    game_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Удалить игру из избранного текущего пользователя"""
    await favorite_crud.remove_from_favorites(db, user.id, game_id)
    return FavoriteRemoveResponse(game_id=game_id, message="Игра удалена из избранного")


@router.get(
    "/{game_id}/check",
    response_model=FavoriteCheckResponse,
    summary="Проверить статус избранного",
)
async def check_favorite(
    game_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Проверить, находится ли игра в избранном"""
    is_fav = await favorite_crud.is_favorite(db, user.id, game_id)

    return FavoriteCheckResponse(
        game_id=game_id,
        is_favorite=is_fav,
    )
