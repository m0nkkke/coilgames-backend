from typing import Annotated

from api.dependencies.auth.user_role import require_moderator
from core.config import settings
from core.exceptions import NotFoundException
from crud.games.game import game_crud
from crud.games.game_video import game_video_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, Query, status
from schemas.games.game_video import GameVideoCreate, GameVideoListResponse, GameVideoResponse, GameVideoUpdate
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix=f"{settings.api.v1.games}/videos", tags=["videos"])


@router.post(
    "/",
    response_model=GameVideoResponse,
    dependencies=[Depends(require_moderator)],
    status_code=status.HTTP_201_CREATED,
    summary="Создать видео",
)
async def create_video(
    data: GameVideoCreate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Создать новое видео для игры"""
    # Проверяем существование игры
    game = await game_crud.get(db, data.game_id)
    if not game:
        raise NotFoundException(f"Игра с ID {data.game_id} не найдена")

    video = await game_video_crud.create(db, data)
    return video


@router.get("/", response_model=GameVideoListResponse, summary="Получить список видео")
async def get_videos(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    game_id: int | None = Query(None, description="Фильтр по игре"),
    platform: str | None = Query(None, description="Фильтр по платформе"),
):
    """Получить список видео с пагинацией и фильтрами"""
    videos, total = await game_video_crud.get_all(db, skip, limit, game_id, platform)
    return GameVideoListResponse(videos=videos, total=total)


@router.get("/game/{game_id}", response_model=list[GameVideoResponse], summary="Получить видео игры")
async def get_videos_by_game(
    game_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить все видео конкретной игры"""
    videos = await game_video_crud.get_by_game(db, game_id)
    return videos


@router.get("/{video_id}", response_model=GameVideoResponse, summary="Получить видео")
async def get_video(
    video_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить видео по ID"""
    video = await game_video_crud.get(db, video_id)
    if not video:
        raise NotFoundException(f"Видео с ID {video_id} не найдено")
    return video


@router.put("/{video_id}", response_model=GameVideoResponse, dependencies=[Depends(require_moderator)], summary="Обновить видео")
async def update_video(
    video_id: int,
    data: GameVideoUpdate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Обновить видео"""
    return await game_video_crud.update(db, video_id, data)


@router.delete(
    "/{video_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_moderator)], summary="Удалить видео"
)
async def delete_video(
    video_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Удалить видео"""
    await game_video_crud.delete(db, video_id)
    return None
