from core.exceptions import NotFoundException
from models.image import Image, ImageEntityType
from schemas.image import ImageCreate, ImageUpdate
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession


class ImageCRUD:
    """CRUD операции для изображений"""

    async def create(self, db: AsyncSession, data: ImageCreate) -> Image:
        """Создать изображение"""
        image = Image(**data.model_dump())

        db.add(image)
        await db.commit()
        await db.refresh(image)

        return image

    async def get(self, db: AsyncSession, image_id: int) -> Image | None:
        """Получить изображение по ID"""
        stmt = select(Image).where(Image.id == image_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_entity(self, db: AsyncSession, entity_type: ImageEntityType, entity_id: int) -> list[Image]:
        """Получить все изображения сущности"""
        stmt = (
            select(Image)
            .where(and_(Image.entity_type == entity_type, Image.entity_id == entity_id))
            .order_by(Image.is_primary.desc(), Image.weight.asc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_primary_image(self, db: AsyncSession, entity_type: ImageEntityType, entity_id: int) -> Image | None:
        """Получить главное изображение сущности"""
        stmt = (
            select(Image)
            .where(and_(Image.entity_type == entity_type, Image.entity_id == entity_id, Image.is_primary == True))
            .limit(1)
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(
        self, db: AsyncSession, skip: int = 0, limit: int = 100, entity_type: ImageEntityType | None = None
    ) -> tuple[list[Image], int]:
        """Получить список изображений с пагинацией"""
        stmt = select(Image)

        # Фильтр по типу сущности
        if entity_type:
            stmt = stmt.where(Image.entity_type == entity_type)

        # Подсчет общего количества
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение с пагинацией
        stmt = stmt.offset(skip).limit(limit).order_by(Image.created_at.desc())
        result = await db.execute(stmt)
        images = result.scalars().all()

        return list(images), total or 0

    async def update(self, db: AsyncSession, image_id: int, data: ImageUpdate) -> Image | None:
        """Обновить изображение"""
        image = await self.get(db, image_id)
        if not image:
            raise NotFoundException(f"Изображение с ID {image_id} не найдено")

        # Обновляем поля
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(image, field, value)

        await db.commit()
        await db.refresh(image)

        return image

    async def set_primary(self, db: AsyncSession, image_id: int) -> Image | None:
        """Установить изображение как главное"""
        image = await self.get(db, image_id)
        if not image:
            raise NotFoundException(f"Изображение с ID {image_id} не найдено")

        # Сбрасываем is_primary у других изображений этой сущности
        stmt = select(Image).where(
            and_(Image.entity_type == image.entity_type, Image.entity_id == image.entity_id, Image.id != image_id)
        )
        result = await db.execute(stmt)
        other_images = result.scalars().all()

        for other_image in other_images:
            other_image.is_primary = False

        # Устанавливаем текущее как главное
        image.is_primary = True

        await db.commit()
        await db.refresh(image)

        return image

    async def delete(self, db: AsyncSession, image_id: int) -> None:
        """Удалить изображение"""
        image = await self.get(db, image_id)
        if not image:
            raise NotFoundException(f"Изображение с ID {image_id} не найдено")
        await db.delete(image)
        await db.commit()

    async def delete_by_entity(self, db: AsyncSession, entity_type: ImageEntityType, entity_id: int) -> int:
        """Удалить все изображения сущности"""
        images = await self.get_by_entity(db, entity_type, entity_id)

        for image in images:
            await db.delete(image)

        await db.commit()

        return len(images)

    async def reorder(self, db: AsyncSession, image_ids_with_weights: list[tuple[int, float]]) -> list[Image]:
        """Изменить порядок изображений"""
        images = []

        for image_id, weight in image_ids_with_weights:
            image = await self.get(db, image_id)
            if image:
                image.weight = weight
                images.append(image)

        await db.commit()

        return images


image_crud = ImageCRUD()
