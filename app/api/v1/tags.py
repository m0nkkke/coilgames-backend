from typing import Annotated

from api.dependencies.auth.user_role import require_moderator
from core.config import settings
from core.exceptions import ConflictException, NotFoundException
from crud.games.tag import tag_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, HTTPException, Query, status
from schemas.games.tag import TagCreate, TagListResponse, TagResponse, TagUpdate
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix=f"{settings.api.v1.games}/tags", tags=["tags"])


@router.post(
    "/",
    response_model=TagResponse,
    dependencies=[Depends(require_moderator)],
    status_code=status.HTTP_201_CREATED,
    summary="Создать тег",
)
async def create_tag(
    data: TagCreate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Создать новый тег"""
    # Проверяем уникальность имени
    existing = await tag_crud.get_by_name(db, data.name)
    if existing:
        raise ConflictException(f"Тег с именем '{data.name}' уже существует")

    tag = await tag_crud.create(db, data)
    return tag


@router.get("/", response_model=TagListResponse, summary="Получить список тегов")
async def get_tags(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    search: str | None = Query(None, description="Поиск по имени"),
):
    """Получить список тегов с пагинацией и поиском"""
    tags, total = await tag_crud.get_all(db, skip, limit, search)
    return TagListResponse(tags=tags, total=total)


@router.get("/with-counts", response_model=list[dict], summary="Получить теги с количеством игр")
async def get_tags_with_game_counts(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить все теги с количеством игр"""
    tags_with_counts = await tag_crud.get_all_with_game_counts(db)

    return [{"id": tag.id, "name": tag.name, "slug": tag.slug, "game_count": count} for tag, count in tags_with_counts]


@router.get("/{tag_id}", response_model=TagResponse, summary="Получить тег")
async def get_tag(
    tag_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить тег по ID"""
    tag = await tag_crud.get(db, tag_id)
    if not tag:
        raise NotFoundException(f"Тег с ID {tag_id} не найден")
    return tag


@router.get("/slug/{slug}", response_model=TagResponse, summary="Получить тег по slug")
async def get_tag_by_slug(
    slug: str,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить тег по slug"""
    tag = await tag_crud.get_by_slug(db, slug)
    if not tag:
        raise NotFoundException(f"Тег со slug '{slug}' не найден")
    return tag


@router.get("/{tag_id}/game-count", response_model=dict, summary="Получить тег с количеством игр")
async def get_tag_with_game_count(
    tag_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить тег с количеством игр"""
    tag, game_count = await tag_crud.get_tag_with_game_count(db, tag_id)
    if not tag:
        raise NotFoundException(f"Тег с ID {tag_id} не найден")

    return {"id": tag.id, "name": tag.name, "slug": tag.slug, "game_count": game_count}


@router.put("/{tag_id}", response_model=TagResponse, dependencies=[Depends(require_moderator)], summary="Обновить тег")
async def update_tag(
    tag_id: int,
    data: TagUpdate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Обновить тег"""
    # Проверяем уникальность имени при обновлении
    if data.name:
        existing = await tag_crud.get_by_name(db, data.name)
        if existing and existing.id != tag_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Тег с именем '{data.name}' уже существует")

    tag = await tag_crud.update(db, tag_id, data)
    if existing and existing.id != tag_id:
        raise ConflictException(f"Тег с именем '{data.name}' уже существует")
    return await tag_crud.update(db, tag_id, data)
    return tag


@router.delete(
    "/{tag_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_moderator)], summary="Удалить тег"
)
async def delete_tag(
    tag_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Удалить тег"""
    await tag_crud.delete(db, tag_id)
    return None
