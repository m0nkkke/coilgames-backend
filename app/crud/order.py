import logging
from datetime import datetime

from core.exceptions import BusinessValidationException, NotFoundException
from crud.games.game_stock import game_stock_crud
from models.cart import Cart
from models.order import Order, OrderStatus
from models.order_item import OrderItem
from models.store import Store
from models.user import User
from schemas.order import OrderCreate, OrderUpdateStatus
from services.level_service import level_service
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

logger = logging.getLogger(__name__)


class OrderCRUD:
    """CRUD операции для заказов"""

    async def _generate_order_number(self, db: AsyncSession) -> str:
        """Генерировать уникальный номер заказа (CIG-2024-00123)"""
        year = datetime.utcnow().year

        # Находим последний заказ за текущий год
        stmt = select(Order).where(Order.order_number.like(f"CIG-{year}-%")).order_by(Order.id.desc()).limit(1)
        result = await db.execute(stmt)
        last_order = result.scalar_one_or_none()

        if last_order:
            # Извлекаем номер из формата CIG-2024-00123
            last_number = int(last_order.order_number.split("-")[-1])
            next_number = last_number + 1
        else:
            next_number = 1

        return f"CIG-{year}-{next_number:05d}"

    async def create_from_cart(self, db: AsyncSession, cart_id: int, data: OrderCreate, user_id: int | None = None) -> Order:
        """Создать заказ из корзины"""
        logger.info("Создание заказа | cart_id=%d | store_id=%d | user_id=%s", cart_id, data.store_id, user_id)
        # Получаем корзину с товарами
        cart_stmt = select(Cart).where(Cart.id == cart_id).options(selectinload(Cart.items))
        cart_result = await db.execute(cart_stmt)
        cart = cart_result.scalar_one_or_none()

        if not cart or not cart.items:
            raise BusinessValidationException("Корзина пуста или не найдена")

        # Проверяем существование магазина
        store_stmt = select(Store).where(Store.id == data.store_id)
        store_result = await db.execute(store_stmt)
        store = store_result.scalar_one_or_none()

        if not store:
            raise NotFoundException(f"Магазин с ID {data.store_id} не найден")

        if not store.is_pickup_available:
            raise BusinessValidationException(f"Самовывоз недоступен в магазине '{store.name}'")

        # Генерируем номер заказа
        order_number = await self._generate_order_number(db)

        # Вычисляем сумму заказа
        subtotal = sum(item.subtotal for item in cart.items)
        discount_amount = None
        discount_percent = None
        total_amount = subtotal

        if data.apply_level_discount and user_id:
            # Загружаем пользователя
            from sqlalchemy import select as sa_select

            user_result = await db.execute(sa_select(User).where(User.id == user_id))
            user = user_result.scalar_one_or_none()

            if user:
                try:
                    from services.level_service import get_tier

                    tier = get_tier(user.level)
                    discount_amount, total_amount = await level_service.apply_level_discount(db, user, subtotal)
                    discount_percent = tier.discount_percent
                    logger.info(
                        "Скидка применена | user_id=%d | уровень=%d | скидка=%s%%",
                        user_id,
                        user.level,
                        discount_percent,
                    )
                except ValueError as e:
                    logger.warning("Скидка недоступна | user_id=%d | причина=%s", user_id, e)

        order = Order(
            order_number=order_number,
            user_id=user_id,
            store_id=data.store_id,
            status=OrderStatus.PENDING,
            subtotal=subtotal,
            discount_percent=discount_percent,
            discount_amount=discount_amount,
            total_amount=total_amount,
            customer_name=data.customer_name,
            customer_phone=data.customer_phone,
            customer_email=data.customer_email,
            customer_comment=data.customer_comment,
        )

        db.add(order)
        await db.flush()  # Получаем ID заказа

        # Создаем товары заказа и резервируем НА СКЛАДЕ ВЫБРАННОГО МАГАЗИНА
        for cart_item in cart.items:
            game = cart_item.game

            # Проверяем доступность игры
            if not game.is_available:
                await db.rollback()
                raise BusinessValidationException(f"Игра '{game.title}' недоступна для заказа")

            # РЕЗЕРВИРУЕМ НА СКЛАДЕ КОНКРЕТНОГО МАГАЗИНА
            try:
                await game_stock_crud.reserve_stock(
                    db,
                    game_id=game.id,
                    store_id=data.store_id,  # ← Ключевое изменение!
                    quantity=cart_item.quantity,
                )
            except ValueError as e:
                # Откатываем заказ если не хватило товара
                await db.rollback()
                raise BusinessValidationException(f"Недостаточно товара '{game.title}' в магазине '{store.name}': {e}")

            # Создаем товар заказа
            order_item = OrderItem(
                order_id=order.id,
                game_id=game.id,
                game_title=game.title,
                game_sku=game.sku,
                quantity=cart_item.quantity,
                price=cart_item.price_at_add,
            )
            db.add(order_item)

        # Очищаем корзину
        for item in cart.items:
            await db.delete(item)

        await db.commit()
        await db.refresh(order, attribute_names=["items", "store"])

        logger.info(
            "Заказ создан | order_number=%s | user_id=%s | total=%s",
            order.order_number,
            user_id,
            total_amount,
        )

        return order

    async def get(self, db: AsyncSession, order_id: int) -> Order | None:
        """Получить заказ по ID"""
        stmt = select(Order).where(Order.id == order_id).options(selectinload(Order.items), selectinload(Order.store))
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_order_number(self, db: AsyncSession, order_number: str) -> Order | None:
        """Получить заказ по номеру"""
        stmt = (
            select(Order).where(Order.order_number == order_number).options(selectinload(Order.items), selectinload(Order.store))
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_user(
        self, db: AsyncSession, user_id: int, skip: int = 0, limit: int = 20, status: OrderStatus | None = None
    ) -> tuple[list[Order], int]:
        """Получить заказы пользователя"""
        stmt = select(Order).where(Order.user_id == user_id)

        if status:
            stmt = stmt.where(Order.status == status)

        # Подсчет
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение
        stmt = stmt.options(selectinload(Order.items)).offset(skip).limit(limit).order_by(Order.created_at.desc())
        result = await db.execute(stmt)
        orders = result.scalars().all()

        return list(orders), total or 0

    async def get_all(
        self, db: AsyncSession, skip: int = 0, limit: int = 50, status: OrderStatus | None = None, store_id: int | None = None
    ) -> tuple[list[Order], int]:
        """Получить все заказы с фильтрами"""
        stmt = select(Order)

        if status:
            stmt = stmt.where(Order.status == status)
        if store_id:
            stmt = stmt.where(Order.store_id == store_id)

        # Подсчет
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await db.scalar(count_stmt)

        # Получение
        stmt = stmt.options(selectinload(Order.items)).offset(skip).limit(limit).order_by(Order.created_at.desc())
        result = await db.execute(stmt)
        orders = result.scalars().all()

        return list(orders), total or 0

    async def update_status(self, db: AsyncSession, order_id: int, data: OrderUpdateStatus) -> Order | None:
        """Обновить статус заказа"""
        order = await self.get(db, order_id)
        if not order:
            raise NotFoundException(f"Заказ с ID {order_id} не найден")

        old_status = order.status
        order.status = data.status

        if data.admin_comment:
            order.admin_comment = data.admin_comment

        # Устанавливаем временные метки
        now = datetime.utcnow()

        if data.status == OrderStatus.CONFIRMED and not order.confirmed_at:
            order.confirmed_at = now
        elif data.status == OrderStatus.READY and not order.ready_at:
            order.ready_at = now
        elif data.status == OrderStatus.COMPLETED and not order.completed_at:
            order.completed_at = now
            # Списываем со склада при выдаче заказа
            await self._complete_order_items(db, order)
        elif data.status == OrderStatus.CANCELLED and not order.cancelled_at:
            order.cancelled_at = now
            # Возвращаем товары на склад при отмене
            await self._return_items_to_stock(db, order)

        await db.commit()
        await db.refresh(order)
        logger.info(
            "Статус заказа изменён | order_number=%s | %s → %s",
            order.order_number,
            old_status.value,
            data.status.value,
        )
        return order

    async def _return_items_to_stock(self, db: AsyncSession, order: Order):
        """Вернуть товары на склад при отмене заказа"""
        for item in order.items:
            await game_stock_crud.release_reservation(db, game_id=item.game_id, store_id=order.store_id, quantity=item.quantity)

        # Если заказ уже был завершён (возврат товара) — отзываем XP
        if order.completed_at is not None and order.user_id:
            from sqlalchemy import select as sa_select

            user_result = await db.execute(sa_select(User).where(User.id == order.user_id))
            user = user_result.scalar_one_or_none()
            if user:
                await level_service.revoke_xp(db, user, order.total_amount)
                logger.info(
                    "XP отозван | user_id=%d | order=%s | сумма=%s",
                    user.id,
                    order.order_number,
                    order.total_amount,
                )

    async def _complete_order_items(self, db: AsyncSession, order: Order):
        """Списать товары со склада при выдаче заказа"""
        for item in order.items:
            # Списываем: quantity -= X, reserved -= X
            await game_stock_crud.complete_order(db, game_id=item.game_id, store_id=order.store_id, quantity=item.quantity)
        # Начисляем XP пользователю за завершённый заказ
        if order.user_id:
            from sqlalchemy import select as sa_select

            user_result = await db.execute(sa_select(User).where(User.id == order.user_id))
            user = user_result.scalar_one_or_none()
            if user:
                await level_service.award_xp(db, user, order.total_amount)
                logger.info(
                    "XP начислен | user_id=%d | order=%s | сумма=%s",
                    user.id,
                    order.order_number,
                    order.total_amount,
                )

    async def get_status_stats(self, db: AsyncSession, store_id: int | None = None) -> dict:
        """Получить статистику по статусам заказов"""
        stmt = select(Order.status, func.count(Order.id)).group_by(Order.status)

        if store_id:
            stmt = stmt.where(Order.store_id == store_id)

        result = await db.execute(stmt)
        stats = {status.value: 0 for status in OrderStatus}

        for status, count in result.all():
            stats[status.value] = count

        stats["total"] = sum(stats.values())

        return stats

    async def cancel(self, db: AsyncSession, order_id: int, admin_comment: str | None = None) -> Order | None:
        """Отменить заказ"""
        return await self.update_status(
            db, order_id, OrderUpdateStatus(status=OrderStatus.CANCELLED, admin_comment=admin_comment)
        )


order_crud = OrderCRUD()
