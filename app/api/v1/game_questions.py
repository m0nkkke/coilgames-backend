from typing import Annotated

from api.dependencies.auth.user_role import require_moderator, require_redactor
from core.auth.fastapi_users import current_user
from core.config import settings
from core.exceptions import ForbiddenException, NotFoundException
from crud.games.game import game_crud
from crud.games.game_question import game_question_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, Query, status
from models.user import User
from schemas.games.game_question import (
    GameQuestionBase,
    GameQuestionCreate,
    GameQuestionListResponse,
    GameQuestionModerate,
    GameQuestionResponse,
    GameQuestionTreeResponse,
    GameQuestionUpdate,
    GameQuestionWithRepliesResponse,
)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix=f"{settings.api.v1.games}/questions", tags=["questions"])


@router.post("/", response_model=GameQuestionResponse, status_code=status.HTTP_201_CREATED, summary="Создать вопрос/ответ")
async def create_question(
    data: GameQuestionCreate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)],
):
    """Создать новый вопрос или ответ"""
    # Проверяем существование игры
    game = await game_crud.get(db, data.game_id)
    if not game:
        raise NotFoundException(f"Игра с ID {data.game_id} не найдена")

    # Если это ответ - проверяем существование родительского вопроса
    if data.parent_id:
        parent = await game_question_crud.get(db, data.parent_id)
        if not parent:
            raise NotFoundException(f"Родительский вопрос с ID {data.parent_id} не найден")

    question = await game_question_crud.create(db, data, user.id, author_name=user.display_name, user_role=user.role)
    return question


def _build_question_response(question: GameQuestionBase) -> GameQuestionResponse:
    return GameQuestionResponse.model_validate(question).model_copy(
        update={"user_image": question.user.image if question.user else None}
    )


def _build_question_with_replies(question: GameQuestionBase) -> GameQuestionWithRepliesResponse:
    return GameQuestionWithRepliesResponse.model_validate(question).model_copy(
        update={
            "user_image": question.user.image if question.user else None,
            "replies": [_build_question_with_replies(r) for r in question.replies],
        }
    )


@router.get("/", response_model=GameQuestionListResponse, summary="Получить список вопросов")
async def get_questions(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    published_only: bool = Query(True, description="Только опубликованные"),
):
    questions, total = await game_question_crud.get_all(db, skip, limit, published_only)
    return GameQuestionListResponse(
        questions=[_build_question_response(q) for q in questions],
        total=total,
    )


@router.get("/game/{game_id}", response_model=GameQuestionListResponse, summary="Получить вопросы игры")
async def get_questions_by_game(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    game_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    published_only: bool = Query(True, description="Только опубликованные"),
    parent_only: bool = Query(True, description="Только корневые вопросы"),
):
    questions, total = await game_question_crud.get_by_game(db, game_id, skip, limit, published_only, parent_only)
    return GameQuestionListResponse(
        questions=[_build_question_response(q) for q in questions],
        total=total,
    )


@router.get("/game/{game_id}/tree", response_model=GameQuestionTreeResponse, summary="Получить дерево вопросов игры")
async def get_question_tree(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    game_id: int,
    published_only: bool = Query(True, description="Только опубликованные"),
):
    questions = await game_question_crud.get_question_tree(db, game_id, published_only)
    return GameQuestionTreeResponse(
        questions=[_build_question_with_replies(q) for q in questions],
        total=len(questions),
    )


@router.get(
    "/user/{user_id}",
    response_model=GameQuestionListResponse,
    dependencies=[Depends(require_moderator)],
    summary="Получить вопросы пользователя",
)
async def get_questions_by_user(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    questions, total = await game_question_crud.get_by_user(db, user_id, skip, limit)
    return GameQuestionListResponse(
        questions=[_build_question_response(q) for q in questions],
        total=total,
    )


@router.get(
    "/pending",
    response_model=GameQuestionListResponse,
    dependencies=[Depends(require_redactor)],
    summary="Получить вопросы на модерации",
)
async def get_pending_questions(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    questions, total = await game_question_crud.get_pending_questions(db, skip, limit)
    return GameQuestionListResponse(
        questions=[_build_question_response(q) for q in questions],
        total=total,
    )


@router.get("/{question_id}", response_model=GameQuestionWithRepliesResponse, summary="Получить вопрос")
async def get_question(question_id: int, db: Annotated[AsyncSession, Depends(db_helper.session_getter)]):
    """Получить вопрос по ID с ответами"""
    question = await game_question_crud.get(db, question_id)
    if not question:
        raise NotFoundException(f"Вопрос с ID {question_id} не найден")
    return GameQuestionWithRepliesResponse.model_validate(question)


@router.put("/{question_id}", response_model=GameQuestionResponse, summary="Обновить вопрос")
async def update_question(
    question_id: int,
    data: GameQuestionUpdate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[int | None, Depends(current_user)],
):
    """Обновить вопрос"""
    # Проверяем что вопрос принадлежит пользователю
    question = await game_question_crud.get(db, question_id)
    if not question:
        raise NotFoundException(f"Вопрос с ID {question_id} не найден")
    if question.user_id != user.id:
        raise ForbiddenException("Вы можете редактировать только свои вопросы")
    return await game_question_crud.update(db, question_id, data)


@router.patch(
    "/{question_id}/moderate",
    response_model=GameQuestionResponse,
    dependencies=[Depends(require_redactor)],
    summary="Модерировать вопрос",
)
async def moderate_question(
    question_id: int, data: GameQuestionModerate, db: Annotated[AsyncSession, Depends(db_helper.session_getter)]
):
    """Модерировать вопрос (опубликовать/отклонить, пометить как официальный)"""
    return await game_question_crud.moderate(db, question_id, data)


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить вопрос")
async def delete_question(
    question_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[int | None, Depends(current_user)],
):
    """Удалить вопрос (и все ответы на него)"""
    question = await game_question_crud.get(db, question_id)
    if not question:
        raise NotFoundException(f"Вопрос с ID {question_id} не найден")
    if question.user_id != user.id:
        raise ForbiddenException("Вы можете удалять только свои вопросы")
    await game_question_crud.delete(db, question_id)
    return None
