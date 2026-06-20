from core.exceptions import NotFoundException
from models.store import Store
from schemas.store import StoreCreate, StoreUpdate
from services.slug_service import slug_service
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession


class StoreCRUD:
    """CRUD операции для магазинов"""

    async def create(self, db: AsyncSession, data: StoreCreate) -> Store:
        """Создать магазин"""
        store = Store(**data.model_dump())

        # Генерируем slug из названия
        store.slug = await slug_service.generate_unique_slug(db, Store, store.name)

        db.add(store)
        await db.commit()
        await db.refresh(store)

        return store

    async def get(self, db: AsyncSession, store_id: int) -> Store | None:
        """Получить магазин по ID"""
        stmt = select(Store).where(Store.id == store_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_slug(self, db: AsyncSession, slug: str) -> Store | None:
        """Получить магазин по slug"""
        stmt = select(Store).where(Store.slug == slug)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(
        self,
        db: AsyncSession,
        skip: int = 0,
        limit: int = 100,
        city: str | None = None,
        is_active: bool | None = None,
        is_pickup_available: bool | None = None,
    ) -> tuple[list[Store], int]:
        """Получить список магазинов с фильтрами"""
        stmt = select(Store)

        # Фильтры
        if city:
            stmt = stmt.where(Store.city.ilike(f"%{city}%"))
        if is_active is not None:
            stmt = stmt.where(Store.is_active == is_active)
        if is_pickup_available is not None:
            stmt = stmt.where(Store.is_pickup_available == is_pickup_available)

        # Подсчет
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение
        stmt = stmt.offset(skip).limit(limit).order_by(Store.city, Store.name)
        result = await db.execute(stmt)
        stores = result.scalars().all()

        return list(stores), total or 0

    async def get_active_stores(self, db: AsyncSession, city: str | None = None) -> list[Store]:
        """Получить активные магазины с доступным самовывозом"""
        stmt = select(Store).where(Store.is_active == True).where(Store.is_pickup_available == True)

        if city:
            stmt = stmt.where(Store.city == city)

        stmt = stmt.order_by(Store.city, Store.name)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_cities(self, db: AsyncSession) -> list[str]:
        """Получить список городов с магазинами"""
        stmt = select(Store.city).where(Store.is_active == True).distinct().order_by(Store.city)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def update(self, db: AsyncSession, store_id: int, data: StoreUpdate) -> Store | None:
        """Обновить магазин"""
        store = await self.get(db, store_id)
        if not store:
            raise NotFoundException(f"Магазин с ID {store_id} не найден")

        # Обновляем поля
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(store, field, value)

        # Если изменилось название - регенерируем slug
        if data.name:
            store.slug = await slug_service.generate_unique_slug(db, Store, data.name, exclude_id=store_id)

        await db.commit()
        await db.refresh(store)

        return store

    async def delete(self, db: AsyncSession, store_id: int) -> None:
        """Удалить магазин"""
        store = await self.get(db, store_id)
        if not store:
            raise NotFoundException(f"Магазин с ID {store_id} не найден")
        await db.delete(store)
        await db.commit()


store_crud = StoreCRUD()
