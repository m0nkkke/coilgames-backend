from models.game_file_chunk import GameFileChunk
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession


class GameFileChunkCRUD:
    """CRUD операции для чанков файлов правил."""

    @staticmethod
    async def search_by_game(
        db: AsyncSession,
        game_id: int,
        query_vector: list[float],
        limit: int = 5,
        min_similarity: float = 0.3,
    ) -> list[dict]:
        """
        Семантический поиск чанков по конкретной игре.

        Args:
            db:           Сессия БД
            game_id:      ID игры — ищем только по её правилам
            query_vector: Вектор запроса пользователя
            limit:        Максимум результатов
            min_similarity: Минимальный порог схожести

        Returns:
            Список чанков с полями: id, chunk_title, content, similarity
        """
        sql = text("""
            SELECT
                id,
                chunk_index,
                chunk_title,
                content,
                1 - (embedding <=> :query_vector) AS similarity
            FROM game_file_chunks
            WHERE
                game_id = :game_id
                AND embedding IS NOT NULL
                AND (1 - (embedding <=> :query_vector)) >= :min_similarity
            ORDER BY embedding <=> :query_vector
            LIMIT :limit
        """)

        result = await db.execute(
            sql,
            {
                "game_id": game_id,
                "query_vector": str(query_vector),
                "min_similarity": min_similarity,
                "limit": limit,
            },
        )

        return [
            {
                "id": row.id,
                "chunk_index": row.chunk_index,
                "chunk_title": row.chunk_title,
                "content": row.content,
                "similarity": float(row.similarity),
            }
            for row in result.fetchall()
        ]

    @staticmethod
    async def get_by_file(
        db: AsyncSession,
        file_id: int,
    ) -> list[GameFileChunk]:
        """Получить все чанки файла в порядке следования."""
        result = await db.execute(
            select(GameFileChunk).where(GameFileChunk.file_id == file_id).order_by(GameFileChunk.chunk_index)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_by_game(
        db: AsyncSession,
        game_id: int,
    ) -> list[GameFileChunk]:
        """Получить все чанки игры в порядке следования."""
        result = await db.execute(
            select(GameFileChunk).where(GameFileChunk.game_id == game_id).order_by(GameFileChunk.chunk_index)
        )
        return list(result.scalars().all())

    @staticmethod
    async def count_by_game(db: AsyncSession, game_id: int) -> int:
        """Количество чанков у игры."""
        result = await db.execute(select(GameFileChunk).where(GameFileChunk.game_id == game_id))
        return len(result.scalars().all())

    @staticmethod
    async def delete_by_file(db: AsyncSession, file_id: int) -> int:
        """Удалить все чанки файла (при переиндексации или удалении файла)."""
        result = await db.execute(delete(GameFileChunk).where(GameFileChunk.file_id == file_id))
        await db.commit()
        return result.rowcount

    @staticmethod
    async def delete_by_game(db: AsyncSession, game_id: int) -> int:
        """Удалить все чанки игры."""
        result = await db.execute(delete(GameFileChunk).where(GameFileChunk.game_id == game_id))
        await db.commit()
        return result.rowcount


game_file_chunk_crud = GameFileChunkCRUD()
