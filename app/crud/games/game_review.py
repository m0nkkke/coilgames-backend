from core.exceptions import NotFoundException
from models.game_review import GameReview
from models.image import Image, ImageEntityType
from schemas.games.game_review import GameReviewCreate, GameReviewModerate, GameReviewUpdate
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


class GameReviewCRUD:
    """CRUD операции для отзывов на игры"""

    async def create(
        self, db: AsyncSession, data: GameReviewCreate, user_id: int | None = None, author_name: str | None = None
    ) -> GameReview:
        """Создать отзыв"""
        review = GameReview(
            **data.model_dump(),
            user_id=user_id,
            author_name=author_name,
            is_approved=False,  # По умолчанию требует модерации
        )

        db.add(review)
        await db.commit()

        return await self.get(db, review.review_id)

    async def get(self, db: AsyncSession, review_id: int) -> GameReview | None:
        """Получить отзыв по ID"""
        stmt = (
            select(GameReview)
            .where(GameReview.review_id == review_id)
            .options(
                selectinload(GameReview.reactions),
                selectinload(GameReview.user),
                selectinload(GameReview.images),
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_game(
        self, db: AsyncSession, game_id: int, skip: int = 0, limit: int = 20, approved_only: bool = True
    ) -> tuple[list[GameReview], int]:
        """Получить отзывы на игру с пагинацией"""
        stmt = select(GameReview).where(GameReview.game_id == game_id)

        # Фильтр по модерации
        if approved_only:
            stmt = stmt.where(GameReview.is_approved == True)

        # Подсчет общего количества
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение с пагинацией
        stmt = (
            stmt.options(
                selectinload(GameReview.reactions),
                selectinload(GameReview.user),
                selectinload(GameReview.images),
            )
            .offset(skip)
            .limit(limit)
            .order_by(GameReview.created_at.desc())
        )
        result = await db.execute(stmt)
        reviews = result.scalars().all()

        return list(reviews), total or 0

    async def get_by_user(self, db: AsyncSession, user_id: int, skip: int = 0, limit: int = 20) -> tuple[list[GameReview], int]:
        """Получить отзывы пользователя"""
        stmt = select(GameReview).where(GameReview.user_id == user_id)

        # Подсчет общего количества
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение с пагинацией
        stmt = (
            stmt.options(
                selectinload(GameReview.reactions),
                selectinload(GameReview.user),
                selectinload(GameReview.images),
            )
            .offset(skip)
            .limit(limit)
            .order_by(GameReview.created_at.desc())
        )
        result = await db.execute(stmt)
        reviews = result.scalars().all()

        return list(reviews), total or 0

    async def get_all(
        self,
        db: AsyncSession,
        skip: int = 0,
        limit: int = 100,
        approved_only: bool = False,
        sort_by: str = "created_at_desc",
    ) -> tuple[list[GameReview], int]:
        """Получить все отзывы"""
        from models.review_reaction import ReviewReaction

        stmt = select(GameReview)

        if approved_only:
            stmt = stmt.where(GameReview.is_approved == True)

        # Подсчет общего количества
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Subquery для лайков
        likes_subq = (
            select(
                ReviewReaction.review_id,
                func.count().filter(ReviewReaction.is_like == True).label("likes_count"),
                func.count().filter(ReviewReaction.is_like == False).label("dislikes_count"),
            )
            .group_by(ReviewReaction.review_id)
            .subquery()
        )

        stmt = stmt.outerjoin(likes_subq, GameReview.review_id == likes_subq.c.review_id)

        if sort_by == "likes_desc":
            stmt = stmt.order_by(func.coalesce(likes_subq.c.likes_count, 0).desc())
        elif sort_by == "likes_asc":
            stmt = stmt.order_by(func.coalesce(likes_subq.c.likes_count, 0).asc())
        elif sort_by == "positive":
            stmt = stmt.order_by(
                (func.coalesce(likes_subq.c.likes_count, 0) - func.coalesce(likes_subq.c.dislikes_count, 0)).desc()
            )
        elif sort_by == "negative":
            stmt = stmt.order_by(
                (func.coalesce(likes_subq.c.dislikes_count, 0) - func.coalesce(likes_subq.c.likes_count, 0)).desc()
            )
        else:
            stmt = stmt.order_by(GameReview.created_at.desc())

        stmt = (
            stmt.options(
                selectinload(GameReview.reactions),
                selectinload(GameReview.user),
                selectinload(GameReview.images),
            )
            .offset(skip)
            .limit(limit)
        )

        result = await db.execute(stmt)
        reviews = result.scalars().all()

        return list(reviews), total or 0

    async def get_review_images(self, db: AsyncSession, review_id: int) -> list[Image]:
        """Получить изображения отзыва"""
        stmt = (
            select(Image)
            .where(and_(Image.entity_type == ImageEntityType.review, Image.entity_id == review_id))
            .order_by(Image.weight.asc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def calculate_average_rating(self, db: AsyncSession, game_id: int) -> tuple[float, int]:
        """Вычислить средний рейтинг и количество отзывов для игры"""
        stmt = select(func.avg(GameReview.rating), func.count(GameReview.review_id)).where(
            and_(GameReview.game_id == game_id, GameReview.is_approved == True, GameReview.rating.isnot(None))
        )
        result = await db.execute(stmt)
        avg_rating, count = result.one()

        return float(avg_rating or 0), int(count or 0)

    async def calculate_global_average_rating(self, db: AsyncSession) -> float:
        """Вычислить средний рейтинг по всем одобренным отзывам"""
        stmt = select(func.avg(GameReview.rating)).where(and_(GameReview.is_approved == True, GameReview.rating.isnot(None)))
        result = await db.scalar(stmt)
        return float(result or 0)

    async def update(self, db: AsyncSession, review_id: int, data: GameReviewUpdate) -> GameReview | None:
        """Обновить отзыв"""
        review = await self.get(db, review_id)
        if not review:
            raise NotFoundException(f"Отзыв с ID {review_id} не найден")

        # Обновляем поля
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(review, field, value)

        await db.commit()
        return await self.get(db, review_id)

    async def moderate(self, db: AsyncSession, review_id: int, data: GameReviewModerate) -> GameReview | None:
        """Модерировать отзыв"""
        review = await self.get(db, review_id)
        if not review:
            raise NotFoundException(f"Отзыв с ID {review_id} не найден")

        review.is_approved = data.is_approved

        await db.commit()
        return await self.get(db, review_id)

    async def delete(self, db: AsyncSession, review_id: int) -> None:
        """Удалить отзыв"""
        review = await self.get(db, review_id)
        if not review:
            raise NotFoundException(f"Отзыв с ID {review_id} не найден")
        await db.delete(review)
        await db.commit()

    async def get_pending_reviews(self, db: AsyncSession, skip: int = 0, limit: int = 50) -> tuple[list[GameReview], int]:
        """Получить отзывы, ожидающие модерации"""
        stmt = select(GameReview).where(GameReview.is_approved == False)

        # Подсчет
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение
        stmt = stmt.options(selectinload(GameReview.user)).offset(skip).limit(limit).order_by(GameReview.created_at.asc())
        result = await db.execute(stmt)
        reviews = result.scalars().all()

        return list(reviews), total or 0


game_review_crud = GameReviewCRUD()
