from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from models.user import User
from sqlalchemy.ext.asyncio import AsyncSession

# Константы

XP_PER_LEVEL = 1000  # XP на один уровень
XP_RATE = Decimal("0.5")  # 50% от суммы заказа = XP


@dataclass(frozen=True)
class Tier:
    """Градация уровней"""

    name: str
    min_level: int
    discount_percent: Decimal  # % скидки


# Таблица градаций —
TIERS: list[Tier] = [
    Tier(name="Новичок", min_level=1, discount_percent=Decimal("0")),
    Tier(name="Любитель", min_level=5, discount_percent=Decimal("3")),
    Tier(name="Знаток", min_level=10, discount_percent=Decimal("5")),
    Tier(name="Мастер", min_level=15, discount_percent=Decimal("7")),
    Tier(name="Эксперт", min_level=20, discount_percent=Decimal("10")),
    Tier(name="Легенда", min_level=30, discount_percent=Decimal("15")),
]


# Функции


def xp_for_amount(amount: Decimal) -> int:
    """Сколько XP даёт сумма заказа"""
    return int(amount * XP_RATE)


def level_from_xp(total_xp: int) -> int:
    """Уровень по суммарному XP. Минимум — 1."""
    return max(1, total_xp // XP_PER_LEVEL)


def xp_to_next_level(total_xp: int) -> int:
    """Сколько XP осталось до следующего уровня"""
    return XP_PER_LEVEL - (total_xp % XP_PER_LEVEL)


def get_tier(level: int) -> Tier:
    """Градация по уровню (последняя подходящая)"""
    current = TIERS[0]
    for tier in TIERS:
        if level >= tier.min_level:
            current = tier
    return current


def get_next_tier(level: int) -> Tier | None:
    """Следующая градация (или None, если максимум)"""
    for tier in TIERS:
        if tier.min_level > level:
            return tier
    return None


def is_discount_available(discount_used_at: datetime | None) -> bool:
    """
    Скидка доступна, если не использовалась в текущем календарном месяце.
    Сгорает 1-го числа следующего месяца.
    """
    if discount_used_at is None:
        return True
    now = datetime.utcnow()
    return not (discount_used_at.year == now.year and discount_used_at.month == now.month)


def calculate_discount(subtotal: Decimal, discount_percent: Decimal) -> Decimal:
    """Сумма скидки, округлённая до копеек"""
    return (subtotal * discount_percent / Decimal("100")).quantize(Decimal("0.01"))


# Сервис (БД)


class LevelService:
    async def award_xp(
        self,
        db: AsyncSession,
        user: User,
        order_total: Decimal,
    ) -> dict:
        """
        Начислить XP за завершённый заказ.
        XP = 50% от итоговой суммы заказа (уже со скидкой).

        Возвращает словарь с деталями начисления — удобно для логов / уведомлений.
        """
        earned_xp = xp_for_amount(order_total)

        old_level = user.level
        user.level_experience += earned_xp
        new_level = level_from_xp(user.level_experience)
        user.level = new_level

        await db.commit()
        await db.refresh(user)

        return {
            "earned_xp": earned_xp,
            "total_xp": user.level_experience,
            "old_level": old_level,
            "new_level": new_level,
            "level_up": new_level > old_level,
        }

    async def apply_level_discount(
        self,
        db: AsyncSession,
        user: User,
        subtotal: Decimal,
    ) -> tuple[Decimal, Decimal]:
        """
        Применить скидку уровня к заказу.

        Возвращает (discount_amount, total_after_discount).
        Выбрасывает ValueError, если скидка недоступна.
        """
        tier = get_tier(user.level)

        if tier.discount_percent == 0:
            raise ValueError("На вашем уровне скидка не предусмотрена")

        if not is_discount_available(user.discount_used_at):
            raise ValueError("Скидка уровня уже использована в этом месяце")

        discount_amount = calculate_discount(subtotal, tier.discount_percent)
        total = subtotal - discount_amount

        # Фиксация использования
        user.discount_used_at = datetime.utcnow()

        return discount_amount, total

    async def revoke_xp(
        self,
        db: AsyncSession,
        user: User,
        order_total: Decimal,
    ) -> dict:
        """
        Отнять XP при отмене завершённого заказа (возврат товара).
        XP не может уйти ниже 0.
        """
        earned_xp = xp_for_amount(order_total)

        old_level = user.level
        old_xp = user.level_experience

        user.level_experience = max(0, user.level_experience - earned_xp)
        user.level = level_from_xp(user.level_experience)

        await db.commit()
        await db.refresh(user)

        return {
            "revoked_xp": old_xp - user.level_experience,
            "old_level": old_level,
            "new_level": user.level,
            "level_down": user.level < old_level,
        }

    def get_level_info(self, user: User) -> dict:
        """
        Полная информация об уровне пользователя.
        Без обращения к БД — только расчёты.
        """
        tier = get_tier(user.level)
        next_tier = get_next_tier(user.level)

        return {
            "level": user.level,
            "total_xp": user.level_experience,
            "xp_to_next_level": xp_to_next_level(user.level_experience),
            "tier_name": tier.name,
            "discount_percent": tier.discount_percent,
            "discount_available": is_discount_available(user.discount_used_at),
            "discount_used_at": user.discount_used_at,
            "next_tier": {
                "name": next_tier.name,
                "min_level": next_tier.min_level,
                "discount_percent": next_tier.discount_percent,
            }
            if next_tier
            else None,
        }


level_service = LevelService()
