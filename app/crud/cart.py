from core.exceptions import BusinessValidationException, NotFoundException
from models.cart import Cart
from models.cart_item import CartItem
from models.game import Game
from models.game_stock import GameStock
from schemas.cart import CartItemCreate, CartItemUpdate
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


class CartCRUD:
    """CRUD операции для корзины"""

    async def get_or_create_cart(self, db: AsyncSession, user_id: int | None = None, session_id: str | None = None) -> Cart:
        """Получить или создать корзину"""
        if not user_id and not session_id:
            raise BusinessValidationException("user_id или session_id должны быть указаны")

        # Ищем существующую корзину
        stmt = select(Cart).options(
            selectinload(Cart.items).selectinload(CartItem.game).selectinload(Game.stocks).selectinload(GameStock.store)
        )

        if user_id:
            stmt = stmt.where(Cart.user_id == user_id)
        else:
            stmt = stmt.where(Cart.session_id == session_id)

        result = await db.execute(stmt)
        cart = result.scalar_one_or_none()

        if cart:
            return cart

        # Создаем новую корзину
        cart = Cart(user_id=user_id, session_id=session_id)
        db.add(cart)
        await db.commit()
        await db.refresh(cart)

        return cart

    async def get_cart(self, db: AsyncSession, cart_id: int) -> Cart | None:
        """Получить корзину по ID"""
        stmt = select(Cart).where(Cart.id == cart_id).options(selectinload(Cart.items).selectinload(CartItem.game))
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def add_item(self, db: AsyncSession, cart_id: int, data: CartItemCreate) -> CartItem:
        """Добавить товар в корзину"""
        # Проверяем существование игры
        game_stmt = select(Game).where(Game.id == data.game_id).options(selectinload(Game.stocks))
        game_result = await db.execute(game_stmt)
        game = game_result.scalar_one_or_none()

        if not game:
            raise NotFoundException(f"Игра с ID {data.game_id} не найдена")

        if not game.is_available:
            raise BusinessValidationException(f"Игра '{game.title}' недоступна для заказа")

        # Проверяем общий доступный остаток по всем магазинам
        total_available = sum(stock.available for stock in game.stocks)
        if total_available < data.quantity:
            raise BusinessValidationException(
                f"Недостаточно товара '{game.title}'. Доступно: {total_available}, запрошено: {data.quantity}"
            )

        # Проверяем, есть ли уже этот товар в корзине
        existing_stmt = select(CartItem).where(and_(CartItem.cart_id == cart_id, CartItem.game_id == data.game_id))
        existing_result = await db.execute(existing_stmt)
        existing_item = existing_result.scalar_one_or_none()

        if existing_item:
            # Обновляем количество
            existing_item.quantity += data.quantity
            await db.commit()
            await db.refresh(existing_item)
            return existing_item

        # Создаем новый товар в корзине
        # Берем актуальную цену
        current_price = game.sale_price if game.is_on_sale else game.base_price

        cart_item = CartItem(cart_id=cart_id, game_id=data.game_id, quantity=data.quantity, price_at_add=current_price)

        db.add(cart_item)
        await db.commit()
        await db.refresh(cart_item)

        return cart_item

    async def update_item(self, db: AsyncSession, item_id: int, data: CartItemUpdate) -> CartItem | None:
        """Обновить количество товара в корзине"""
        stmt = select(CartItem).where(CartItem.id == item_id).options(selectinload(CartItem.game).selectinload(Game.stocks))
        result = await db.execute(stmt)
        item = result.scalar_one_or_none()

        if not item:
            raise NotFoundException(f"Позиция корзины с ID {item_id} не найдена")

        # Проверяем доступность по всем складам
        total_available = sum(stock.available for stock in item.game.stocks)
        if total_available < data.quantity:
            raise BusinessValidationException(f"Недостаточно товара. Доступно: {total_available}, запрошено: {data.quantity}")

        item.quantity = data.quantity

        await db.commit()
        await db.refresh(item)

        return item

    async def remove_item(self, db: AsyncSession, item_id: int) -> bool:
        """Удалить товар из корзины"""
        stmt = select(CartItem).where(CartItem.id == item_id)
        result = await db.execute(stmt)
        item = result.scalar_one_or_none()

        if not item:
            return False

        await db.delete(item)
        await db.commit()

        return True

    async def clear_cart(self, db: AsyncSession, cart_id: int) -> bool:
        """Очистить корзину"""
        cart = await self.get_cart(db, cart_id)
        if not cart:
            return False

        for item in cart.items:
            await db.delete(item)

        await db.commit()

        return True

    async def merge_carts(self, db: AsyncSession, anonymous_session_id: str, user_id: int) -> Cart:
        """Объединить анонимную корзину с корзиной пользователя при входе"""
        # Получаем анонимную корзину
        anonymous_cart = await self.get_or_create_cart(db, session_id=anonymous_session_id)

        if not anonymous_cart.items:
            return await self.get_or_create_cart(db, user_id=user_id)

        # Получаем или создаем корзину пользователя
        user_cart = await self.get_or_create_cart(db, user_id=user_id)

        # Переносим товары из анонимной корзины
        for anon_item in anonymous_cart.items:
            # Проверяем, есть ли уже такой товар в корзине пользователя
            existing_stmt = select(CartItem).where(and_(CartItem.cart_id == user_cart.id, CartItem.game_id == anon_item.game_id))
            existing_result = await db.execute(existing_stmt)
            existing_item = existing_result.scalar_one_or_none()

            if existing_item:
                # Увеличиваем количество
                existing_item.quantity += anon_item.quantity
            else:
                # Создаем новый товар
                new_item = CartItem(
                    cart_id=user_cart.id,
                    game_id=anon_item.game_id,
                    quantity=anon_item.quantity,
                    price_at_add=anon_item.price_at_add,
                )
                db.add(new_item)

        # Удаляем анонимную корзину
        await db.delete(anonymous_cart)

        await db.commit()
        await db.refresh(user_cart)

        return user_cart

    async def validate_cart(self, db: AsyncSession, cart_id: int, store_id: int | None = None) -> tuple[bool, list[str]]:
        """
        Проверить корзину перед оформлением заказа

        Args:
            cart_id: ID корзины
            store_id: ID магазина (если указан - проверяем наличие в конкретном магазине)

        Возвращает: (is_valid, error_messages)
        """
        cart = await self.get_cart(db, cart_id)
        if not cart or not cart.items:
            return False, ["Cart is empty"]

        errors = []

        for item in cart.items:
            game = item.game

            # Проверяем доступность
            if not game.is_available:
                errors.append(f"'{game.title}' is no longer available")

            if store_id:
                # Проверяем наличие в КОНКРЕТНОМ магазине
                stock = None
                for s in game.stocks:
                    if s.store_id == store_id:
                        stock = s
                        break

                if not stock or stock.available < item.quantity:
                    available = stock.available if stock else 0
                    errors.append(
                        f"Not enough stock for '{game.title}' at selected store. Available: {available}, in cart: {item.quantity}"
                    )
            else:
                # Проверяем общее наличие по всем магазинам
                total_available = sum(s.available for s in game.stocks)
                if total_available < item.quantity:
                    errors.append(f"Not enough stock for '{game.title}'. Available: {total_available}, in cart: {item.quantity}")

            # Проверяем изменение цены (опционально - предупреждение)
            current_price = game.sale_price if game.is_on_sale else game.base_price
            if current_price != item.price_at_add:
                errors.append(f"Price for '{game.title}' has changed. Was: {item.price_at_add}, now: {current_price}")

        return len(errors) == 0, errors


cart_crud = CartCRUD()
