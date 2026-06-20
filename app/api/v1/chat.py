import logging
from typing import Annotated

from ai.model_manager import ModelResponse
from ai.rag_pipeline import convert_messages_to_history, rag_pipeline
from api.dependencies.auth.user_role import require_admin
from api.dependencies.cache import GameCacheDep
from api.dependencies.rate_limit import chat_rate_limit
from core.auth.fastapi_users import current_user
from core.config import settings
from core.exceptions import BusinessValidationException, NotFoundException
from crud.chat import chat_crud
from crud.games.game import game_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, HTTPException, Request, status
from models.user import User
from schemas.chat import (
    AIResponseCreate,
    ChatRequest,
    ChatResponse,
    MessageCreate,
    SessionListResponse,
    UserSessionResponse,
)
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix=settings.api.v1.chat,
    tags=["chat"],
)


@router.post("/send", response_model=ChatResponse, summary="Отправить сообщение в чат")
async def send_message(
    request: Request,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    cache: GameCacheDep,
    chat_request: ChatRequest,
    user: Annotated[User, Depends(current_user)],
    _: Annotated[None, Depends(chat_rate_limit)],
):
    """
    Отправить сообщение AI-консультанту.

    Режимы (mode):
    - recommend   — подбор игры по описанию (game_id не нужен)
    - rules       — вопрос по правилам игры (game_id обязателен)
    - first_move  — объяснение первого хода (game_id обязателен)
    """
    # --- Получить или создать сессию ---
    if chat_request.session_id:
        session = await chat_crud.get_session(db, chat_request.session_id, user.id)
        if not session:
            raise NotFoundException("Сессия не найдена")
        if not session.is_active:
            raise BusinessValidationException("Сессия неактивна")
    else:
        session = await chat_crud.get_active_session(db, user.id)
        if not session:
            session = await chat_crud.create_session(db, user.id)

    # --- Получить название игры для режимов rules / first_move ---
    game_title: str | None = None
    if chat_request.mode in ("rules", "first_move"):
        game = await game_crud.get(db, chat_request.game_id)
        if not game:
            raise NotFoundException(f"Игра с ID {chat_request.game_id} не найдена")
        game_title = game.title

    # --- Сохранить сообщение пользователя ---
    user_message = await chat_crud.add_message(
        db,
        session.id,
        MessageCreate(role="user", content=chat_request.message),
    )

    # --- Конвертировать историю сессии ---
    history = convert_messages_to_history(session.messages)

    try:
        if chat_request.mode == "recommend":
            # recommend не кэшируем — персональный контекст
            ai_result = await rag_pipeline.answer(
                db=db,
                user_message=chat_request.message,
                session_history=history,
            )

        elif chat_request.mode == "rules":
            # Проверяем кэш
            cached_text = await cache.get_rules(chat_request.game_id, chat_request.message)
            if cached_text:
                logger.info("RAG rules: cache HIT game_id=%d", chat_request.game_id)
                ai_result = ModelResponse(
                    text=cached_text,
                    model_name="cache",
                    tokens_used=0,
                    latency_ms=0,
                )
            else:
                ai_result = await rag_pipeline.answer_rules(
                    db=db,
                    game_id=chat_request.game_id,
                    game_title=game_title,
                    user_message=chat_request.message,
                    session_history=history,
                )
                # Кэшируем только реальные ответы модели (не статичные заглушки)
                if ai_result.model_name != "static":
                    await cache.set_rules(
                        chat_request.game_id,
                        chat_request.message,
                        ai_result.text,
                    )

        elif chat_request.mode == "first_move":
            cached_text = await cache.get_first_move(chat_request.game_id)
            if cached_text:
                logger.info("RAG first_move: cache HIT game_id=%d", chat_request.game_id)
                ai_result = ModelResponse(
                    text=cached_text,
                    model_name="cache",
                    tokens_used=0,
                    latency_ms=0,
                )
            else:
                ai_result = await rag_pipeline.answer_first_move(
                    db=db,
                    game_id=chat_request.game_id,
                    game_title=game_title,
                    session_history=history,
                )
                if ai_result.model_name != "static":
                    await cache.set_first_move(
                        chat_request.game_id,
                        ai_result.text,
                    )
        else:
            raise BusinessValidationException(f"Неизвестный режим: {chat_request.mode}")

    except (NotFoundException, BusinessValidationException):
        raise
    except Exception as exc:
        logger.exception("Ошибка RAG-пайплайна: %s", exc)
        raise HTTPException(status_code=502, detail="Сервис AI временно недоступен.")

    # --- Сохранить ответ ассистента ---
    assistant_message = await chat_crud.add_message(
        db,
        session.id,
        MessageCreate(role="assistant", content=ai_result.text),
    )

    # --- Сохранить метрики ---
    ai_metrics = await chat_crud.add_ai_response_metrics(
        db,
        AIResponseCreate(
            session_id=session.id,
            model_name=ai_result.model_name,
            tokens_used=ai_result.tokens_used,
            latency_ms=ai_result.latency_ms,
        ),
    )

    return ChatResponse(
        session_id=session.id,
        user_message=user_message,
        assistant_message=assistant_message,
        ai_metrics=ai_metrics,
    )


@router.get("/session/active", response_model=UserSessionResponse | None, summary="Получить активную сессию")
async def get_active_session(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить текущую активную сессию пользователя."""
    return await chat_crud.get_active_session(db, user.id)


@router.post("/session/new", response_model=UserSessionResponse, summary="Создать новую сессию")
async def create_new_session(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Создать новую сессию (деактивирует предыдущие)."""
    return await chat_crud.create_session(db, user.id)


@router.post("/session/{session_id}/close", response_model=UserSessionResponse, summary="Деактивировать сессию")
async def close_session(
    session_id: int,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Закрыть (деактивировать) сессию."""
    session = await chat_crud.deactivate_session(db, session_id, user.id)
    if not session:
        raise NotFoundException(f"Сессия с ID {session_id} не найдена")
    return session


@router.get("/session/{session_id}", response_model=UserSessionResponse, summary="Получить историю сообщений в сессии")
async def get_session(
    session_id: int,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить сессию со всеми сообщениями."""
    session = await chat_crud.get_session(db, session_id, user.id)
    if not session:
        raise NotFoundException(f"Сессия с ID {session_id} не найдена")
    return session


@router.get(
    "/sessions",
    dependencies=[Depends(require_admin)],
    response_model=list[SessionListResponse],
    summary="Получить список сессий пользователя",
)
async def get_user_sessions(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user_id: int,
    skip: int = 0,
    limit: int = 20,
):
    """[Admin] Получить список всех сессий указанного пользователя."""
    return await chat_crud.get_user_sessions(db, user_id, skip, limit)


@router.delete(
    "/session/{session_id}",
    dependencies=[Depends(require_admin)],
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить сессию",
)
async def delete_session(
    session_id: int,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """[Admin] Удалить сессию."""
    return await chat_crud.delete_session(db, session_id, user.id)
