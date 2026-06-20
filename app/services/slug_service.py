from slugify import slugify
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class SlugService:
    """Сервис для генерации уникальных slug"""

    @staticmethod
    def generate_base_slug(text: str) -> str:
        """
        Генерировать базовый slug из текста

        Поддерживает:
        - Кириллицу (транслитерация)
        - Латиницу
        - Цифры
        - Убирает спецсимволы
        """
        return slugify(text)

    @staticmethod
    async def generate_unique_slug(
        db: AsyncSession,
        model,
        text: str,
        exclude_id: int = None,
    ) -> str:
        """
        Генерировать уникальный slug для модели

        Args:
            db: Сессия БД
            model: Модель SQLAlchemy (Game, Category, etc)
            text: Исходный текст (название)
            exclude_id: ID записи для исключения (при обновлении)

        Returns:
            Уникальный slug

        Example:
            "Каркассон" -> "karkassон"
            "Каркассон" (если занято) -> "karkassон-2"
            "Каркассон" (если занято) -> "karkassон-3"
        """
        base_slug = SlugService.generate_base_slug(text)
        slug = base_slug
        counter = 1

        while True:
            # Проверяем существование
            stmt = select(model).where(model.slug == slug)

            # Исключаем текущую запись при обновлении
            if exclude_id:
                stmt = stmt.where(model.id != exclude_id)

            result = await db.execute(stmt)
            existing = result.scalar_one_or_none()

            if not existing:
                return slug

            # Добавляем счетчик
            counter += 1
            slug = f"{base_slug}-{counter}"

    @staticmethod
    async def ensure_slug(
        db: AsyncSession,
        model,
        instance,
        title_field: str = "title",
    ) -> str:
        """
        Убедиться что у модели есть slug, если нет - сгенерировать

        Args:
            db: Сессия БД
            model: Модель SQLAlchemy
            instance: Экземпляр модели
            title_field: Имя поля с названием

        Returns:
            Slug
        """
        if instance.slug:
            return instance.slug

        title = getattr(instance, title_field)
        slug = await SlugService.generate_unique_slug(db, model, title, exclude_id=instance.id)

        instance.slug = slug
        await db.commit()

        return slug


slug_service = SlugService()
