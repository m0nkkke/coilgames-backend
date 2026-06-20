from core.exceptions import NotFoundException
from models.game_question import GameQuestion
from models.user import UserRole
from schemas.games.game_question import GameQuestionCreate, GameQuestionModerate, GameQuestionUpdate
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import set_committed_value


class GameQuestionCRUD:
    """CRUD операции для вопросов об играх"""

    async def create(
        self,
        db: AsyncSession,
        data: GameQuestionCreate,
        user_id: int | None = None,
        author_name: str | None = None,
        user_role: str | None = None,
    ) -> GameQuestion:
        """Создать вопрос/ответ"""
        is_official = user_role in (UserRole.ADMIN, UserRole.MODERATOR, UserRole.REDACTOR)
        content_type = "answer" if data.parent_id else "question"
        question = GameQuestion(
            **data.model_dump(),
            user_id=user_id,
            author_name=author_name,
            is_published=is_official,  # По умолчанию для пользователей модерация
            is_official=is_official,
            content_type=content_type,
        )

        db.add(question)
        await db.commit()
        await db.refresh(question)

        return question

    async def get(self, db: AsyncSession, question_id: int) -> GameQuestion | None:
        """Получить вопрос по ID"""
        stmt = (
            select(GameQuestion)
            .where(GameQuestion.question_id == question_id)
            .options(
                selectinload(GameQuestion.replies),
                selectinload(GameQuestion.user),
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_game(
        self,
        db: AsyncSession,
        game_id: int,
        skip: int = 0,
        limit: int = 20,
        published_only: bool = True,
        parent_only: bool = True,  # Только корневые вопросы (без parent_id)
    ) -> tuple[list[GameQuestion], int]:
        """Получить вопросы по игре"""
        stmt = select(GameQuestion).where(GameQuestion.game_id == game_id)

        # Фильтр по модерации
        if published_only:
            stmt = stmt.where(GameQuestion.is_published == True)

        # Фильтр только корневых вопросов
        if parent_only:
            stmt = stmt.where(GameQuestion.parent_id.is_(None))

        # Подсчет общего количества
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение с пагинацией и загрузкой ответов
        stmt = (
            stmt.options(
                selectinload(GameQuestion.replies),
                selectinload(GameQuestion.user),
            )
            .offset(skip)
            .limit(limit)
            .order_by(GameQuestion.created_at.desc())
        )
        result = await db.execute(stmt)
        questions = result.scalars().all()

        return list(questions), total or 0

    async def get_question_tree(self, db: AsyncSession, game_id: int, published_only: bool = True) -> list[GameQuestion]:
        """Получить дерево вопросов и ответов для игры"""
        # Получаем корневые вопросы
        stmt = select(GameQuestion).where(and_(GameQuestion.game_id == game_id, GameQuestion.parent_id.is_(None)))

        if published_only:
            stmt = stmt.where(GameQuestion.is_published == True)

        stmt = stmt.order_by(GameQuestion.created_at.desc())

        result = await db.execute(stmt)
        questions = list(result.scalars().all())

        # Рекурсивно загружаем ответы
        for question in questions:
            await self._load_replies_recursive(db, question, published_only)

        return questions

    async def _load_replies_recursive(self, db: AsyncSession, question: GameQuestion, published_only: bool):
        """Рекурсивная загрузка ответов"""
        stmt = select(GameQuestion).where(GameQuestion.parent_id == question.question_id).options(selectinload(GameQuestion.user))

        if published_only:
            stmt = stmt.where(GameQuestion.is_published == True)

        stmt = stmt.order_by(GameQuestion.created_at.asc())

        result = await db.execute(stmt)
        replies = list(result.scalars().all())

        # ВАЖНО: так не будет lazy-loading → нет MissingGreenlet
        set_committed_value(question, "replies", replies)

        # Рекурсивная загрузка вложенных ответов
        for reply in replies:
            await self._load_replies_recursive(db, reply, published_only)

    async def get_by_user(self, db: AsyncSession, user_id: int, skip: int = 0, limit: int = 20) -> tuple[list[GameQuestion], int]:
        """Получить вопросы пользователя"""
        stmt = select(GameQuestion).where(GameQuestion.user_id == user_id)

        # Подсчет общего количества
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение с пагинацией
        stmt = stmt.options(selectinload(GameQuestion.user)).offset(skip).limit(limit).order_by(GameQuestion.created_at.desc())
        result = await db.execute(stmt)
        questions = result.scalars().all()

        return list(questions), total or 0

    async def get_all(
        self, db: AsyncSession, skip: int = 0, limit: int = 100, published_only: bool = False
    ) -> tuple[list[GameQuestion], int]:
        """Получить все вопросы"""
        stmt = select(GameQuestion)

        if published_only:
            stmt = stmt.where(GameQuestion.is_published == True)

        # Подсчет общего количества
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение с пагинацией
        stmt = stmt.options(selectinload(GameQuestion.user)).offset(skip).limit(limit).order_by(GameQuestion.created_at.desc())
        result = await db.execute(stmt)
        questions = result.scalars().all()

        return list(questions), total or 0

    async def update(self, db: AsyncSession, question_id: int, data: GameQuestionUpdate) -> GameQuestion | None:
        """Обновить вопрос"""
        question = await self.get(db, question_id)
        if not question:
            raise NotFoundException(f"Вопрос с ID {question_id} не найден")

        # Обновляем поля
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(question, field, value)

        await db.commit()
        await db.refresh(question)

        return question

    async def moderate(self, db: AsyncSession, question_id: int, data: GameQuestionModerate) -> GameQuestion | None:
        """Модерировать вопрос"""
        question = await self.get(db, question_id)
        if not question:
            raise NotFoundException(f"Вопрос с ID {question_id} не найден")

        question.is_published = data.is_published
        question.is_official = data.is_official

        await db.commit()
        await db.refresh(question)

        return question

    async def delete(self, db: AsyncSession, question_id: int) -> None:
        """Удалить вопрос (и все ответы на него)"""
        question = await self.get(db, question_id)
        if not question:
            raise NotFoundException(f"Вопрос с ID {question_id} не найден")

        await db.delete(question)
        await db.commit()

    async def get_pending_questions(self, db: AsyncSession, skip: int = 0, limit: int = 50) -> tuple[list[GameQuestion], int]:
        """Получить вопросы, ожидающие модерации"""
        stmt = select(GameQuestion).where(GameQuestion.is_published == False)

        # Подсчет
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение
        stmt = stmt.options(selectinload(GameQuestion.user)).offset(skip).limit(limit).order_by(GameQuestion.created_at.asc())
        result = await db.execute(stmt)
        questions = result.scalars().all()

        return list(questions), total or 0


game_question_crud = GameQuestionCRUD()
