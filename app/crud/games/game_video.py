from core.exceptions import NotFoundException
from models.game_video import GameVideo
from schemas.games.game_video import GameVideoCreate, GameVideoUpdate
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession


class GameVideoCRUD:
    """CRUD операции для видео игр"""

    async def create(self, db: AsyncSession, data: GameVideoCreate) -> GameVideo:
        """Создать видео"""
        video = GameVideo(**data.model_dump())

        db.add(video)
        await db.commit()
        await db.refresh(video)

        return video

    async def get(self, db: AsyncSession, video_id: int) -> GameVideo | None:
        """Получить видео по ID"""
        stmt = select(GameVideo).where(GameVideo.video_id == video_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_game(self, db: AsyncSession, game_id: int) -> list[GameVideo]:
        """Получить все видео игры"""
        stmt = select(GameVideo).where(GameVideo.game_id == game_id).order_by(GameVideo.created_at.desc())
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_all(
        self, db: AsyncSession, skip: int = 0, limit: int = 100, game_id: int | None = None, platform: str | None = None
    ) -> tuple[list[GameVideo], int]:
        """Получить список видео с пагинацией"""
        stmt = select(GameVideo)

        # Фильтры
        if game_id:
            stmt = stmt.where(GameVideo.game_id == game_id)
        if platform:
            stmt = stmt.where(GameVideo.video_platform == platform)

        # Подсчет общего количества
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение с пагинацией
        stmt = stmt.offset(skip).limit(limit).order_by(GameVideo.created_at.desc())
        result = await db.execute(stmt)
        videos = result.scalars().all()

        return list(videos), total or 0

    async def update(self, db: AsyncSession, video_id: int, data: GameVideoUpdate) -> GameVideo | None:
        """Обновить видео"""
        video = await self.get(db, video_id)
        if not video:
            raise NotFoundException(f"Видео с ID {video_id} не найдено")

        # Обновляем поля
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(video, field, value)

        await db.commit()
        await db.refresh(video)

        return video

    async def delete(self, db: AsyncSession, video_id: int) -> None:
        """Удалить видео"""
        video = await self.get(db, video_id)
        if not video:
            raise NotFoundException(f"Видео с ID {video_id} не найдено")

        await db.delete(video)
        await db.commit()

    async def delete_by_game(self, db: AsyncSession, game_id: int) -> int:
        """Удалить все видео игры"""
        videos = await self.get_by_game(db, game_id)

        for video in videos:
            await db.delete(video)

        await db.commit()

        return len(videos)


game_video_crud = GameVideoCRUD()
