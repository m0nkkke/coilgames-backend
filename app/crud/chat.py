from datetime import datetime, timezone

from core.exceptions import NotFoundException
from models.chat import AIResponse, Message, UserSession
from schemas.chat import (
    AIResponseCreate,
    MessageCreate,
    SessionListResponse,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


class ChatCRUD:
    """CRUD операции для чат-сессий"""

    @staticmethod
    async def create_session(
        db: AsyncSession,
        user_id: int,
    ) -> UserSession:
        """Создать новую сессию для пользователя"""
        await ChatCRUD.deactivate_user_sessions(db, user_id)

        session = UserSession(
            user_id=user_id,
            is_active=True,
        )
        db.add(session)
        await db.commit()

        # db.refresh() не загружает relationships в async SQLAlchemy —
        # нужен явный selectinload, иначе MissingGreenlet при сериализации
        result = await db.execute(
            select(UserSession)
            .options(
                selectinload(UserSession.messages),
                selectinload(UserSession.ai_responses),
            )
            .where(UserSession.id == session.id)
        )
        return result.scalar_one()

    @staticmethod
    async def get_session(
        db: AsyncSession,
        session_id: int,
        user_id: int,
    ) -> UserSession | None:
        """Получить сессию по ID с проверкой владельца"""
        stmt = (
            select(UserSession)
            .options(
                selectinload(UserSession.messages),
                selectinload(UserSession.ai_responses),
            )
            .where(
                UserSession.id == session_id,
                UserSession.user_id == user_id,
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_active_session(
        db: AsyncSession,
        user_id: int,
    ) -> UserSession | None:
        """Получить активную сессию пользователя"""
        stmt = (
            select(UserSession)
            .options(
                selectinload(UserSession.messages),
                selectinload(UserSession.ai_responses),
            )
            .where(
                UserSession.user_id == user_id,
                UserSession.is_active == True,
            )
            .order_by(UserSession.started_at.desc())
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def deactivate_session(
        db: AsyncSession,
        session_id: int,
        user_id: int,
    ) -> UserSession | None:
        """Деактивировать сессию"""
        session = await ChatCRUD.get_session(db, session_id, user_id)
        if session and session.is_active:
            session.is_active = False
            session.ended_at = datetime.now(timezone.utc)
            await db.commit()

            # Перечитываем с relationships после commit
            result = await db.execute(
                select(UserSession)
                .options(
                    selectinload(UserSession.messages),
                    selectinload(UserSession.ai_responses),
                )
                .where(UserSession.id == session_id)
            )
            return result.scalar_one()
        return session

    @staticmethod
    async def deactivate_user_sessions(
        db: AsyncSession,
        user_id: int,
    ) -> None:
        """Деактивировать все активные сессии пользователя"""
        stmt = select(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.is_active == True,
        )
        result = await db.execute(stmt)
        sessions = result.scalars().all()

        for session in sessions:
            session.is_active = False
            session.ended_at = datetime.now(timezone.utc)

        await db.commit()

    @staticmethod
    async def add_message(
        db: AsyncSession,
        session_id: int,
        message_data: MessageCreate,
    ) -> Message:
        """Добавить сообщение в сессию"""
        message = Message(
            session_id=session_id,
            role=message_data.role,
            content=message_data.content,
        )
        db.add(message)
        await db.commit()
        await db.refresh(message)
        return message

    @staticmethod
    async def add_ai_response_metrics(
        db: AsyncSession,
        metrics_data: AIResponseCreate,
    ) -> AIResponse:
        """Добавить метрики AI ответа"""
        ai_response = AIResponse(
            session_id=metrics_data.session_id,
            model_name=metrics_data.model_name,
            tokens_used=metrics_data.tokens_used,
            latency_ms=metrics_data.latency_ms,
        )
        db.add(ai_response)
        await db.commit()
        await db.refresh(ai_response)
        return ai_response

    @staticmethod
    async def get_session_messages(
        db: AsyncSession,
        session_id: int,
        user_id: int,
        limit: int | None = None,
    ) -> list[Message]:
        """Получить сообщения сессии"""
        stmt = (
            select(Message)
            .join(UserSession)
            .where(
                Message.session_id == session_id,
                UserSession.user_id == user_id,
            )
            .order_by(Message.timestamp.asc())
        )

        if limit:
            stmt = stmt.limit(limit)

        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_user_sessions(
        db: AsyncSession,
        user_id: int,
        skip: int = 0,
        limit: int = 20,
    ) -> list[SessionListResponse]:
        """Получить список сессий пользователя с количеством сообщений"""
        stmt = (
            select(
                UserSession.id,
                UserSession.started_at,
                UserSession.ended_at,
                UserSession.is_active,
                func.count(Message.id).label("message_count"),
            )
            .outerjoin(Message, Message.session_id == UserSession.id)
            .where(UserSession.user_id == user_id)
            .group_by(UserSession.id)
            .order_by(UserSession.started_at.desc())
            .offset(skip)
            .limit(limit)
        )

        result = await db.execute(stmt)
        rows = result.all()

        return [
            SessionListResponse(
                id=row.id,
                started_at=row.started_at,
                ended_at=row.ended_at,
                is_active=row.is_active,
                message_count=row.message_count,
            )
            for row in rows
        ]

    @staticmethod
    async def delete_session(db, session_id, user_id) -> None:
        session = await ChatCRUD.get_session(db, session_id, user_id)
        if not session:
            raise NotFoundException(f"Сессия с ID {session_id} не найдена")
        await db.delete(session)
        await db.commit()


chat_crud = ChatCRUD()
