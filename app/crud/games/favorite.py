from core.exceptions import ConflictException, NotFoundException
from models.associations import user_favorite_games
from models.game import Game
from sqlalchemy import delete, exists, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


class FavoriteCRUD:
    async def get_favorites(
        self,
        db: AsyncSession,
        user_id: int,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[Game], int]:
        """Получить избранные игры пользователя с пагинацией"""

        # Подсчет total
        count_stmt = select(func.count()).select_from(user_favorite_games).where(user_favorite_games.c.user_id == user_id)
        total = (await db.execute(count_stmt)).scalar_one()

        # Получение игры
        stmt = (
            select(Game)
            .join(user_favorite_games, Game.id == user_favorite_games.c.game_id)
            .where(user_favorite_games.c.user_id == user_id)
            .options(selectinload(Game.categories), selectinload(Game.tags))
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(stmt)
        games = result.scalars().all()

        return list(games), total

    async def add_to_favorites(
        self,
        db: AsyncSession,
        user_id: int,
        game_id: int,
    ) -> bool:
        """Добавить игру в избранное. Возвращает False если уже есть."""

        # Проверка существования игры
        game_exists = (await db.execute(select(exists().where(Game.id == game_id)))).scalar_one()

        if not game_exists:
            raise NotFoundException(f"Игра с ID {game_id} не найдена")

        # Проверка дубликата
        already_exists = (
            await db.execute(
                select(
                    exists().where(
                        user_favorite_games.c.user_id == user_id,
                        user_favorite_games.c.game_id == game_id,
                    )
                )
            )
        ).scalar_one()

        if already_exists:
            raise ConflictException("Игра уже в избранном")

        await db.execute(
            insert(user_favorite_games).values(
                user_id=user_id,
                game_id=game_id,
            )
        )
        await db.commit()
        return True

    async def remove_from_favorites(
        self,
        db: AsyncSession,
        user_id: int,
        game_id: int,
    ) -> bool:
        """Удалить игру из избранного. Возвращает False если не было."""

        result = await db.execute(
            delete(user_favorite_games).where(
                user_favorite_games.c.user_id == user_id,
                user_favorite_games.c.game_id == game_id,
            )
        )
        await db.commit()
        if result.rowcount == 0:
            raise NotFoundException("Такой игры нет в избранном")

    async def is_favorite(
        self,
        db: AsyncSession,
        user_id: int,
        game_id: int,
    ) -> bool:
        """Проверить, есть ли игра в избранном пользователя"""

        result = await db.execute(
            select(
                exists().where(
                    user_favorite_games.c.user_id == user_id,
                    user_favorite_games.c.game_id == game_id,
                )
            )
        )
        return result.scalar_one()


favorite_crud = FavoriteCRUD()
