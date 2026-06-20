import logging
from decimal import Decimal

from core.exceptions import NotFoundException
from crud.games.game_stock import game_stock_crud
from models.category import Category
from models.game import Game
from models.game_stock import GameStock
from models.image import Image, ImageEntityType
from models.tag import Tag
from schemas.games.game import GameCreate, GameSearchFilters, GameUpdate, SortField
from services.slug_service import slug_service
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

logger = logging.getLogger(__name__)


class GameCRUD:
    """CRUD операции для игр"""

    async def create(self, db: AsyncSession, data: GameCreate) -> Game:
        """Создать игру"""
        # Извлекаем category_ids, tag_ids и stocks
        game_data = data.model_dump(exclude={"category_ids", "tag_ids", "stocks"})
        game = Game(**game_data)

        # Генерируем slug из title
        game.slug = await slug_service.generate_unique_slug(db, Game, game.title)

        # Добавляем категории
        if data.category_ids:
            categories = await db.execute(select(Category).where(Category.id.in_(data.category_ids)))
            game.categories = list(categories.scalars().all())

        # Добавляем теги
        if data.tag_ids:
            tags = await db.execute(select(Tag).where(Tag.id.in_(data.tag_ids)))
            game.tags = list(tags.scalars().all())

        db.add(game)
        await db.flush()  # Получаем game.id

        # Создаем остатки по магазинам
        if data.stocks:
            for stock_data in data.stocks:
                await game_stock_crud.add_stock(db, game_id=game.id, store_id=stock_data.store_id, quantity=stock_data.quantity)

        await db.commit()
        result = await db.execute(
            select(Game)
            .options(
                selectinload(Game.categories),
                selectinload(Game.tags),
            )
            .where(Game.id == game.id)
        )
        return result.scalar_one()

    async def get(self, db: AsyncSession, game_id: int, load_relations: bool = False) -> Game | None:
        """Получить игру по ID"""
        stmt = select(Game).where(Game.id == game_id)

        if load_relations:
            stmt = stmt.options(
                selectinload(Game.categories),
                selectinload(Game.tags),
                selectinload(Game.videos),
                selectinload(Game.files),
                selectinload(Game.stocks).selectinload(GameStock.store),
                selectinload(Game.images),
            )

        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_slug(self, db: AsyncSession, slug: str, load_relations: bool = True) -> Game | None:
        """Получить игру по slug"""
        stmt = select(Game).where(Game.slug == slug)

        if load_relations:
            stmt = stmt.options(
                selectinload(Game.categories),
                selectinload(Game.tags),
                selectinload(Game.videos),
                selectinload(Game.files),
                selectinload(Game.images),
                selectinload(Game.stocks).selectinload(GameStock.store),
            )

        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_sku(self, db: AsyncSession, sku: str) -> Game | None:
        """Получить игру по SKU"""
        stmt = select(Game).where(Game.sku == sku)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_game_images(self, db: AsyncSession, game_id: int) -> list[Image]:
        """Получить все изображения игры"""
        stmt = (
            select(Image)
            .where(and_(Image.entity_type == ImageEntityType.game, Image.entity_id == game_id))
            .order_by(Image.is_primary.desc(), Image.weight.asc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_all(
        self, db: AsyncSession, skip: int = 0, limit: int = 20, filters: GameSearchFilters | None = None
    ) -> tuple[list[Game], int]:

        effective_price = case(
            (and_(Game.is_on_sale == True, Game.sale_price.isnot(None)), Game.sale_price), else_=Game.base_price
        )

        sort_map = {
            SortField.PRICE_ASC: effective_price.asc(),
            SortField.PRICE_DESC: effective_price.desc(),
            SortField.RATING_ASC: Game.average_rating.asc(),
            SortField.RATING_DESC: Game.average_rating.desc(),
            SortField.REVIEWS_ASC: Game.review_count.asc(),
            SortField.REVIEWS_DESC: Game.review_count.desc(),
            SortField.NEWEST: Game.created_at.desc(),
            SortField.OLDEST: Game.created_at.asc(),
        }

        sort_order = sort_map.get(filters.sort if filters else None, Game.created_at.desc())

        base_stmt = select(Game)
        if filters:
            base_stmt = self._apply_filters(base_stmt, filters)

        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total = await db.scalar(count_stmt)

        stmt = (
            base_stmt.options(
                selectinload(Game.categories),
                selectinload(Game.tags),
            )
            .order_by(sort_order)
            .offset(skip)
            .limit(limit)
        )

        result = await db.execute(stmt)
        return list(result.scalars().all()), total or 0

    def _apply_filters(self, stmt, filters: GameSearchFilters):
        """Применить фильтры к запросу"""
        if filters.search:
            search_term = f"%{filters.search}%"
            stmt = stmt.where(or_(Game.title.ilike(search_term), Game.short_description.ilike(search_term)))

        # Фильтр по категориям
        if filters.category_ids:
            stmt = stmt.join(Game.categories).where(Category.id.in_(filters.category_ids))

        # Фильтр по тегам
        if filters.tag_ids:
            stmt = stmt.join(Game.tags).where(Tag.id.in_(filters.tag_ids))

        # Фильтр по цене
        if filters.min_price is not None:
            stmt = stmt.where(Game.base_price >= filters.min_price)
        if filters.max_price is not None:
            stmt = stmt.where(Game.base_price <= filters.max_price)

        # Фильтр по игрокам
        if filters.min_players is not None:
            stmt = stmt.where(Game.min_players >= filters.min_players)
        if filters.max_players is not None:
            stmt = stmt.where(Game.max_players <= filters.max_players)

        # Фильтр по детским играм
        if filters.is_for_kids is not None:
            stmt = stmt.where(Game.is_for_kids == filters.is_for_kids)

        # Фильтр по наличию
        if filters.is_available is not None:
            stmt = stmt.where(Game.is_available == filters.is_available)

        # Фильтр по скидке
        if filters.is_on_sale is not None:
            stmt = stmt.where(Game.is_on_sale == filters.is_on_sale)

        # Фильтр по времени
        if filters.time_playing_min and filters.time_playing_max:
            ranges = zip(filters.time_playing_min, filters.time_playing_max)
            stmt = stmt.where(
                or_(
                    *[
                        and_(Game.average_time_playing >= min_val, Game.average_time_playing <= max_val)
                        for min_val, max_val in ranges
                    ]
                )
            )

        # Фильтр по сложности
        if filters.difficulty_level is not None:
            stmt = stmt.where(Game.difficulty_level == filters.difficulty_level)

        # Фильтр по рейтингу
        if filters.min_rating is not None:
            stmt = stmt.where(Game.average_rating >= filters.min_rating)

        # Фильтр по издателю
        if filters.publishers:
            stmt = stmt.where(or_(*[Game.publisher.ilike(f"%{p}%") for p in filters.publishers]))

        return stmt

    async def get_featured_games(self, db: AsyncSession, limit: int = 10) -> list[Game]:
        """Получить рекомендуемые игры (с высоким рейтингом)"""
        stmt = (
            select(Game)
            .where(and_(Game.is_available == True, Game.average_rating >= 4.0))
            .options(selectinload(Game.categories), selectinload(Game.tags))
            .order_by(Game.average_rating.desc(), Game.review_count.desc())
            .limit(limit)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_new_games(self, db: AsyncSession, limit: int = 20) -> list[Game]:
        """Получить новые игры"""
        stmt = (
            select(Game)
            .where(Game.is_available == True)
            .options(selectinload(Game.categories), selectinload(Game.tags))
            .order_by(Game.created_at.desc())
            .limit(limit)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def update(self, db: AsyncSession, game_id: int, data: GameUpdate) -> Game | None:
        """Обновить игру"""
        game = await self.get(db, game_id, load_relations=True)
        if not game:
            raise NotFoundException(f"Игра с ID {game_id} не найдена")

        # Извлекаем category_ids и tag_ids
        update_data = data.model_dump(exclude_unset=True, exclude={"category_ids", "tag_ids"})

        # Обновляем поля
        for field, value in update_data.items():
            setattr(game, field, value)

        # Если изменился title - регенерируем slug
        if data.title:
            game.slug = await slug_service.generate_unique_slug(db, Game, data.title, exclude_id=game_id)

        # Обновляем категории
        if data.category_ids is not None:
            categories = await db.execute(select(Category).where(Category.id.in_(data.category_ids)))
            game.categories = list(categories.scalars().all())

        # Обновляем теги
        if data.tag_ids is not None:
            tags = await db.execute(select(Tag).where(Tag.id.in_(data.tag_ids)))
            game.tags = list(tags.scalars().all())

        await db.commit()
        result = await db.execute(
            select(Game)
            .options(
                selectinload(Game.categories),
                selectinload(Game.tags),
            )
            .where(Game.id == game.id)
        )
        return result.scalar_one()

    async def update_rating(self, db: AsyncSession, game_id: int, average_rating: Decimal, review_count: int) -> Game | None:
        """Обновить рейтинг игры"""
        game = await self.get(db, game_id)
        if not game:
            raise NotFoundException(f"Игра с ID {game_id} не найдена")

        game.average_rating = average_rating
        game.review_count = review_count

        await db.commit()
        await db.refresh(game)

        return game

    async def delete(self, db: AsyncSession, game_id: int) -> None:
        """Удалить игру"""
        game = await self.get(db, game_id)
        if not game:
            raise NotFoundException(f"Игра с ID {game_id} не найдена")

        await db.delete(game)
        await db.commit()

    async def search(self, db: AsyncSession, query: str, skip: int = 0, limit: int = 20) -> tuple[list[Game], int]:
        """Поиск игр по названию и описанию"""
        search_term = f"%{query}%"
        stmt = (
            select(Game)
            .where(
                or_(
                    Game.title.ilike(search_term),
                    Game.short_description.ilike(search_term),
                    Game.full_description.ilike(search_term),
                )
            )
            .options(selectinload(Game.categories), selectinload(Game.tags))
        )

        # Подсчет
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение
        stmt = stmt.offset(skip).limit(limit).order_by(Game.average_rating.desc())
        result = await db.execute(stmt)
        games = result.scalars().all()

        return list(games), total or 0

    async def get_publishers(self, db: AsyncSession) -> tuple[list[str], int]:
        """Получить список всех издателей"""
        stmt = select(Game.publisher).where(Game.publisher.is_not(None)).distinct().order_by(Game.publisher)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        result = await db.execute(stmt)
        publishers = result.scalars().all()

        return list(publishers), total or 0


game_crud = GameCRUD()
