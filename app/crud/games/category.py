from core.exceptions import NotFoundException
from models.associations import game_categories
from models.category import Category
from schemas.games.category import CategoryCreate, CategoryUpdate
from services.slug_service import slug_service
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


class CategoryCRUD:
    """CRUD операции для категорий"""

    async def create(self, db: AsyncSession, data: CategoryCreate) -> Category:
        """Создать категорию"""
        category = Category(**data.model_dump())

        # Генерируем slug из name
        category.slug = await slug_service.generate_unique_slug(db, Category, category.name)

        db.add(category)
        await db.commit()
        await db.refresh(category)

        return category

    async def get(self, db: AsyncSession, category_id: int) -> Category | None:
        """Получить категорию по ID"""
        stmt = select(Category).where(Category.id == category_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_slug(self, db: AsyncSession, slug: str) -> Category | None:
        """Получить категорию по slug"""
        stmt = select(Category).where(Category.slug == slug)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_children(self, db: AsyncSession, category_id: int) -> Category | None:
        """Получить категорию с дочерними категориями"""
        stmt = select(Category).where(Category.id == category_id).options(selectinload(Category.children))
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(
        self, db: AsyncSession, skip: int = 0, limit: int = 100, parent_id: int | None = None
    ) -> tuple[list[Category], int]:
        """Получить список категорий с пагинацией"""
        # Базовый запрос
        stmt = select(Category)

        # Фильтр по родительской категории
        if parent_id is not None:
            stmt = stmt.where(Category.parent_id == parent_id)

        # Подсчет общего количества
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение с пагинацией
        stmt = stmt.offset(skip).limit(limit).order_by(Category.name)
        result = await db.execute(stmt)
        categories = result.scalars().all()

        return list(categories), total or 0

    async def get_root_categories(self, db: AsyncSession) -> list[Category]:
        """Получить корневые категории (без родителя)"""
        stmt = select(Category).where(Category.parent_id.is_(None)).order_by(Category.name)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_category_tree(self, db: AsyncSession, parent_id: int | None = None) -> list[Category]:
        """Получить дерево категорий (рекурсивно)"""
        stmt = (
            select(Category)
            .where(Category.parent_id == parent_id)
            .options(selectinload(Category.children))
            .order_by(Category.name)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_category_with_game_count(self, db: AsyncSession, category_id: int) -> tuple[Category | None, int]:
        """Получить категорию с количеством игр"""
        # Получаем категорию
        category = await self.get(db, category_id)
        if not category:
            return None, 0

        # Подсчитываем количество игр
        count_stmt = select(func.count()).select_from(game_categories).where(game_categories.c.category_id == category_id)
        game_count = await db.scalar(count_stmt)

        return category, game_count or 0

    async def get_all_with_game_counts(self, db: AsyncSession, parent_id: int | None = None) -> list[tuple[Category, int]]:
        """Получить все категории с количеством игр в каждой"""
        # Запрос категорий с подсчетом игр
        stmt = (
            select(Category, func.count(game_categories.c.game_id).label("game_count"))
            .outerjoin(game_categories, Category.id == game_categories.c.category_id)
            .group_by(Category.id)
            .order_by(Category.name)
        )

        # Фильтр по родительской категории
        if parent_id is not None:
            stmt = stmt.where(Category.parent_id == parent_id)

        result = await db.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]

    async def update(self, db: AsyncSession, category_id: int, data: CategoryUpdate) -> Category | None:
        """Обновить категорию"""
        category = await self.get(db, category_id)
        if not category:
            raise NotFoundException(f"Категория с ID {category_id} не найдена")

        # Обновляем поля
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(category, field, value)

        # Если изменилось имя - регенерируем slug
        if data.name:
            category.slug = await slug_service.generate_unique_slug(db, Category, data.name, exclude_id=category_id)

        await db.commit()
        await db.refresh(category)

        return category

    async def delete(self, db: AsyncSession, category_id: int) -> None:
        """Удалить категорию"""
        category = await self.get(db, category_id)
        if not category:
            raise NotFoundException(f"Категория с ID {category_id} не найдена")

        await db.delete(category)
        await db.commit()


category_crud = CategoryCRUD()
