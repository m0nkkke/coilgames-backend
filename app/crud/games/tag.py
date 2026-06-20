from core.exceptions import NotFoundException
from models.associations import game_tags
from models.tag import Tag
from schemas.games.tag import TagCreate, TagUpdate
from services.slug_service import slug_service
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession


class TagCRUD:
    """CRUD операции для тегов"""

    async def create(self, db: AsyncSession, data: TagCreate) -> Tag:
        """Создать тег"""
        tag = Tag(**data.model_dump())

        # Генерируем slug из name
        tag.slug = await slug_service.generate_unique_slug(db, Tag, tag.name)

        db.add(tag)
        await db.commit()
        await db.refresh(tag)

        return tag

    async def get(self, db: AsyncSession, tag_id: int) -> Tag | None:
        """Получить тег по ID"""
        stmt = select(Tag).where(Tag.id == tag_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_slug(self, db: AsyncSession, slug: str) -> Tag | None:
        """Получить тег по slug"""
        stmt = select(Tag).where(Tag.slug == slug)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(self, db: AsyncSession, name: str) -> Tag | None:
        """Получить тег по имени"""
        stmt = select(Tag).where(Tag.name == name)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(
        self, db: AsyncSession, skip: int = 0, limit: int = 100, search: str | None = None
    ) -> tuple[list[Tag], int]:
        """Получить список тегов с пагинацией"""
        stmt = select(Tag)

        # Поиск по имени
        if search:
            stmt = stmt.where(Tag.name.ilike(f"%{search}%"))

        # Подсчет общего количества
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение с пагинацией
        stmt = stmt.offset(skip).limit(limit).order_by(Tag.name)
        result = await db.execute(stmt)
        tags = result.scalars().all()

        return list(tags), total or 0

    async def get_all_with_game_counts(self, db: AsyncSession) -> list[tuple[Tag, int]]:
        """Получить все теги с количеством игр"""
        stmt = (
            select(Tag, func.count(game_tags.c.game_id).label("game_count"))
            .outerjoin(game_tags, Tag.id == game_tags.c.tag_id)
            .group_by(Tag.id)
            .order_by(Tag.name)
        )

        result = await db.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]

    async def get_tag_with_game_count(self, db: AsyncSession, tag_id: int) -> tuple[Tag | None, int]:
        """Получить тег с количеством игр"""
        tag = await self.get(db, tag_id)
        if not tag:
            return None, 0

        count_stmt = select(func.count()).select_from(game_tags).where(game_tags.c.tag_id == tag_id)
        game_count = await db.scalar(count_stmt)

        return tag, game_count or 0

    async def update(self, db: AsyncSession, tag_id: int, data: TagUpdate) -> Tag | None:
        """Обновить тег"""
        tag = await self.get(db, tag_id)
        if not tag:
            raise NotFoundException(f"Тег с ID {tag_id} не найден")

        # Обновляем поля
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(tag, field, value)

        # Если изменилось имя - регенерируем slug
        if data.name:
            tag.slug = await slug_service.generate_unique_slug(db, Tag, data.name, exclude_id=tag_id)

        await db.commit()
        await db.refresh(tag)

        return tag

    async def delete(self, db: AsyncSession, tag_id: int) -> None:
        """Удалить тег"""
        tag = await self.get(db, tag_id)
        if not tag:
            raise NotFoundException(f"Тег с ID {tag_id} не найден")
        await db.delete(tag)
        await db.commit()

    async def get_or_create(self, db: AsyncSession, name: str) -> Tag:
        """Получить или создать тег по имени"""
        tag = await self.get_by_name(db, name)
        if tag:
            return tag

        return await self.create(db, TagCreate(name=name))


tag_crud = TagCRUD()
