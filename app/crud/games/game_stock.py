# crud/game_stock.py
from core.exceptions import BusinessValidationException
from models.game_stock import GameStock
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


class GameStockCRUD:
    """CRUD для складского учета"""

    async def get_or_create(self, db: AsyncSession, game_id: int, store_id: int) -> GameStock:
        """Получить или создать запись об остатке"""
        stmt = select(GameStock).where(and_(GameStock.game_id == game_id, GameStock.store_id == store_id))
        result = await db.execute(stmt)
        stock = result.scalar_one_or_none()

        if stock:
            return stock

        # Создаем новую запись
        stock = GameStock(game_id=game_id, store_id=store_id, quantity=0, reserved=0)
        db.add(stock)
        await db.commit()
        await db.refresh(stock)

        return stock

    async def add_stock(self, db: AsyncSession, game_id: int, store_id: int, quantity: int) -> GameStock:
        """Добавить товар на склад (приход)"""
        stock = await self.get_or_create(db, game_id, store_id)
        stock.quantity += quantity

        await db.commit()
        await db.refresh(stock)

        return stock

    async def reserve_stock(self, db: AsyncSession, game_id: int, store_id: int, quantity: int) -> GameStock:
        """Зарезервировать товар под заказ"""
        stock = await self.get_or_create(db, game_id, store_id)

        if stock.available < quantity:
            raise BusinessValidationException(f"Недостаточно товара. Доступно: {stock.available}, запрошено: {quantity}")

        stock.reserved += quantity

        await db.commit()
        await db.refresh(stock)

        return stock

    async def release_reservation(self, db: AsyncSession, game_id: int, store_id: int, quantity: int) -> GameStock:
        """Снять резерв (при отмене заказа)"""
        stock = await self.get_or_create(db, game_id, store_id)
        stock.reserved = max(0, stock.reserved - quantity)

        await db.commit()
        await db.refresh(stock)

        return stock

    async def complete_order(self, db: AsyncSession, game_id: int, store_id: int, quantity: int) -> GameStock:
        """Завершить заказ (списать со склада)"""
        stock = await self.get_or_create(db, game_id, store_id)

        # Снимаем резерв и уменьшаем количество
        stock.reserved -= quantity
        stock.quantity -= quantity

        await db.commit()
        await db.refresh(stock)

        return stock

    async def get_by_game(self, db: AsyncSession, game_id: int) -> list[GameStock]:
        """Получить остатки игры по всем магазинам"""
        stmt = (
            select(GameStock)
            .where(GameStock.game_id == game_id)
            .options(selectinload(GameStock.store))
            .order_by(GameStock.store_id)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_store(self, db: AsyncSession, store_id: int, only_available: bool = True) -> list[GameStock]:
        """Получить остатки всех игр в магазине"""
        stmt = select(GameStock).where(GameStock.store_id == store_id)

        if only_available:
            stmt = stmt.where(GameStock.quantity > GameStock.reserved)

        result = await db.execute(stmt)
        return list(result.scalars().all())


game_stock_crud = GameStockCRUD()
