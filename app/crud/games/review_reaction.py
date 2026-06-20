from core.exceptions import NotFoundException
from models.review_reaction import ReviewReaction
from schemas.games.review_reaction import ReviewReactionCreate, ReviewReactionStats, ReviewReactionUpdate
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession


class ReviewReactionCRUD:
    """CRUD операции для реакций на отзывы"""

    async def create(self, db: AsyncSession, data: ReviewReactionCreate, user_id: int) -> ReviewReaction:
        """Создать реакцию"""
        # Проверяем, есть ли уже реакция от этого пользователя
        existing = await self.get_user_reaction(db, data.review_id, user_id)
        if existing:
            # Если есть - обновляем
            return await self.update(db, existing.reaction_id, ReviewReactionUpdate(is_like=data.is_like))

        reaction = ReviewReaction(review_id=data.review_id, user_id=user_id, is_like=data.is_like)

        db.add(reaction)
        await db.commit()
        await db.refresh(reaction)

        return reaction

    async def get(self, db: AsyncSession, reaction_id: int) -> ReviewReaction | None:
        """Получить реакцию по ID"""
        stmt = select(ReviewReaction).where(ReviewReaction.reaction_id == reaction_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_reaction(self, db: AsyncSession, review_id: int, user_id: int) -> ReviewReaction | None:
        """Получить реакцию пользователя на отзыв"""
        stmt = select(ReviewReaction).where(and_(ReviewReaction.review_id == review_id, ReviewReaction.user_id == user_id))
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_review_reactions(self, db: AsyncSession, review_id: int) -> list[ReviewReaction]:
        """Получить все реакции на отзыв"""
        stmt = select(ReviewReaction).where(ReviewReaction.review_id == review_id).order_by(ReviewReaction.created_at.desc())
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_reaction_stats(self, db: AsyncSession, review_id: int, user_id: int | None = None) -> ReviewReactionStats:
        """Получить статистику реакций на отзыв"""
        # Подсчитываем лайки
        likes_stmt = (
            select(func.count())
            .select_from(ReviewReaction)
            .where(and_(ReviewReaction.review_id == review_id, ReviewReaction.is_like == True))
        )
        likes_count = await db.scalar(likes_stmt) or 0

        # Подсчитываем дизлайки
        dislikes_stmt = (
            select(func.count())
            .select_from(ReviewReaction)
            .where(and_(ReviewReaction.review_id == review_id, ReviewReaction.is_like == False))
        )
        dislikes_count = await db.scalar(dislikes_stmt) or 0

        # Получаем реакцию пользователя
        user_reaction = None
        if user_id:
            reaction = await self.get_user_reaction(db, review_id, user_id)
            if reaction:
                user_reaction = reaction.is_like

        return ReviewReactionStats(
            review_id=review_id, likes_count=likes_count, dislikes_count=dislikes_count, user_reaction=user_reaction
        )

    async def update(self, db: AsyncSession, reaction_id: int, data: ReviewReactionUpdate) -> ReviewReaction | None:
        """Обновить реакцию (изменить лайк на дизлайк или наоборот)"""
        reaction = await self.get(db, reaction_id)
        if not reaction:
            raise NotFoundException(f"Реакция с ID {reaction_id} не найдена")

        reaction.is_like = data.is_like

        await db.commit()
        await db.refresh(reaction)

        return reaction

    async def delete(self, db: AsyncSession, reaction_id: int) -> None:
        """Удалить реакцию"""
        reaction = await self.get(db, reaction_id)
        if not reaction:
            raise NotFoundException(f"Реакция с ID {reaction_id} не найдена")
        await db.delete(reaction)
        await db.commit()

    async def delete_user_reaction(self, db: AsyncSession, review_id: int, user_id: int) -> None:
        """Удалить реакцию пользователя на отзыв"""
        reaction = await self.get_user_reaction(db, review_id, user_id)
        if not reaction:
            raise NotFoundException("Реакция пользователя на этот отзыв не найдена")
        await db.delete(reaction)
        await db.commit()

    async def toggle_reaction(self, db: AsyncSession, review_id: int, user_id: int, is_like: bool) -> ReviewReaction | None:
        """Переключить реакцию (создать, обновить или удалить)"""
        existing = await self.get_user_reaction(db, review_id, user_id)

        if not existing:
            # Создаем новую реакцию
            return await self.create(db, ReviewReactionCreate(review_id=review_id, is_like=is_like), user_id)

        if existing.is_like == is_like:
            # Если нажали на ту же кнопку - удаляем реакцию
            await self.delete(db, existing.reaction_id)
            return None

        # Меняем реакцию
        return await self.update(db, existing.reaction_id, ReviewReactionUpdate(is_like=is_like))


review_reaction_crud = ReviewReactionCRUD()
