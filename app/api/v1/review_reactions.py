from typing import Annotated

from core.auth.fastapi_users import current_user
from core.config import settings
from core.exceptions import ForbiddenException, NotFoundException
from crud.games.game_review import game_review_crud
from crud.games.review_reaction import review_reaction_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, status
from models.user import User
from schemas.games.review_reaction import ReviewReactionCreate, ReviewReactionResponse, ReviewReactionStats, ReviewReactionUpdate
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix=f"{settings.api.v1.games}/reviews/reactions", tags=["review-reactions"])


@router.post("/", response_model=ReviewReactionResponse, status_code=status.HTTP_201_CREATED, summary="Создать реакцию")
async def create_reaction(
    data: ReviewReactionCreate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Создать или обновить реакцию на отзыв"""
    # Проверяем существование отзыва
    review = await game_review_crud.get(db, data.review_id)
    if not review:
        raise NotFoundException(f"Отзыв с ID {data.review_id} не найден")

    reaction = await review_reaction_crud.create(db, data, user.id)
    return reaction


@router.get("/review/{review_id}/stats", response_model=ReviewReactionStats, summary="Получить статистику реакций")
async def get_reaction_stats(
    review_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Получить статистику реакций на отзыв"""
    # Проверяем существование отзыва
    review = await game_review_crud.get(db, review_id)
    if not review:
        raise NotFoundException(f"Отзыв с ID {review_id} не найден")

    stats = await review_reaction_crud.get_reaction_stats(db, review_id, user.id)
    return stats


@router.get("/review/{review_id}/my", response_model=ReviewReactionResponse | None, summary="Получить мою реакцию")
async def get_my_reaction(
    review_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Получить реакцию текущего пользователя на отзыв"""
    reaction = await review_reaction_crud.get_user_reaction(db, review_id, user.id)
    return reaction


@router.post("/toggle", response_model=ReviewReactionResponse | None, summary="Переключить реакцию")
async def toggle_reaction(
    review_id: int,
    is_like: bool,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """
    Переключить реакцию на отзыв

    - Если реакции нет - создать
    - Если реакция другая - изменить
    - Если та же реакция - удалить
    """
    # Проверяем существование отзыва
    review = await game_review_crud.get(db, review_id)
    if not review:
        raise NotFoundException(f"Отзыв с ID {review_id} не найден")

    reaction = await review_reaction_crud.toggle_reaction(db, review_id, user.id, is_like)
    return reaction


@router.put("/{reaction_id}", response_model=ReviewReactionResponse, summary="Обновить реакцию")
async def update_reaction(
    reaction_id: int,
    data: ReviewReactionUpdate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Обновить реакцию (изменить лайк на дизлайк или наоборот)"""
    # Проверяем что реакция принадлежит пользователю
    reaction = await review_reaction_crud.get(db, reaction_id)
    if not reaction:
        raise NotFoundException(f"Реакция с ID {reaction_id} не найдена")
    if reaction.user.id != user.id:
        raise ForbiddenException("Вы можете редактировать только свои реакции")
    return await review_reaction_crud.update(db, reaction_id, data)


@router.delete("/{reaction_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить реакцию")
async def delete_reaction(
    reaction_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Удалить реакцию"""
    reaction = await review_reaction_crud.get(db, reaction_id)
    if not reaction:
        raise NotFoundException(f"Реакция с ID {reaction_id} не найдена")
    if reaction.user.id != user.id:
        raise ForbiddenException("Вы можете удалять только свои реакции")
    await review_reaction_crud.delete(db, reaction_id)
    return None


@router.delete("/review/{review_id}/my", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить мою реакцию на отзыв")
async def delete_my_reaction(
    review_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Удалить реакцию текущего пользователя на отзыв"""
    await review_reaction_crud.delete_user_reaction(db, review_id, user.id)
    return None
