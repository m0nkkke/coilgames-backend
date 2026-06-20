from collections.abc import Sequence

from core.exceptions import NotFoundException
from models.game_file import GameFile
from schemas.games.game_file import GameFileCreate, GameFileUpdate
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession


class GameFileCRUD:
    """CRUD операции для файлов игр"""

    async def create(self, db: AsyncSession, data: GameFileCreate) -> GameFile:
        """Создать файл"""
        game_file = GameFile(**data.model_dump())
        db.add(game_file)
        await db.commit()
        await db.refresh(game_file)
        return game_file

    async def get(self, db: AsyncSession, file_id: int) -> GameFile | None:
        """Получить файл по ID"""
        result = await db.execute(select(GameFile).where(GameFile.file_id == file_id))
        return result.scalar_one_or_none()

    async def get_by_game(self, db: AsyncSession, game_id: int, file_type: str | None = None) -> Sequence[GameFile]:
        """Получить все файлы игры с опциональной фильтрацией по типу"""
        query = select(GameFile).where(GameFile.game_id == game_id)

        if file_type:
            query = query.where(GameFile.file_type == file_type)

        query = query.order_by(GameFile.created_at.desc())

        result = await db.execute(query)
        return result.scalars().all()

    async def get_all(
        self, db: AsyncSession, skip: int = 0, limit: int = 100, file_type: str | None = None
    ) -> tuple[Sequence[GameFile], int]:
        """Получить список всех файлов с пагинацией"""
        query = select(GameFile)

        if file_type:
            query = query.where(GameFile.file_type == file_type)

        # Подсчет общего количества
        count_query = select(GameFile.file_id)
        if file_type:
            count_query = count_query.where(GameFile.file_type == file_type)

        count_result = await db.execute(count_query)
        total = len(count_result.scalars().all())

        # Получение файлов с пагинацией
        query = query.order_by(GameFile.created_at.desc()).offset(skip).limit(limit)
        result = await db.execute(query)
        files = result.scalars().all()

        return files, total

    async def update(self, db: AsyncSession, file_id: int, data: GameFileUpdate) -> GameFile | None:
        """Обновить файл"""
        game_file = await self.get(db, file_id)
        if not game_file:
            raise NotFoundException(f"Файл с ID {file_id} не найден")

        update_data = data.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            setattr(game_file, field, value)

        await db.commit()
        await db.refresh(game_file)
        return game_file

    async def delete(self, db: AsyncSession, file_id: int) -> bool:
        """Удалить файл"""
        result = await db.execute(delete(GameFile).where(GameFile.file_id == file_id))
        await db.commit()
        return result.rowcount > 0

    async def delete_by_game(self, db: AsyncSession, game_id: int) -> int:
        """Удалить все файлы игры"""
        result = await db.execute(delete(GameFile).where(GameFile.game_id == game_id))
        await db.commit()
        return result.rowcount

    async def get_total_size_by_game(self, db: AsyncSession, game_id: int) -> int:
        """Получить общий размер всех файлов игры"""
        result = await db.execute(select(GameFile).where(GameFile.game_id == game_id))
        files = result.scalars().all()
        return sum(file.file_size for file in files)


# Экземпляр для использования
game_file_crud = GameFileCRUD()
