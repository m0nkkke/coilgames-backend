from dataclasses import dataclass, field

from models.game import Game
from models.game_file import GameFile
from models.game_question import GameQuestion
from models.game_review import GameReview
from models.game_stock import GameStock
from models.order import Order
from models.user import User
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass
class DashboardStats:
    total_users: int = 0
    active_users: int = 0
    total_games: int = 0
    available_games: int = 0
    on_sale_games: int = 0
    total_orders: int = 0
    orders_by_status: dict = field(default_factory=dict)
    reviews_pending: int = 0
    questions_pending: int = 0
    files_not_indexed: int = 0
    out_of_stock_positions: int = 0


class DashboardRepository:
    def __init__(self, session: AsyncSession):
        self._s = session

    async def get_stats(self) -> DashboardStats:
        stats = DashboardStats()

        stats.total_users = await self._count(select(func.count()).select_from(User))
        stats.active_users = await self._count(
            select(func.count()).select_from(User).where(User.is_active == True)  # noqa: E712
        )

        stats.total_games = await self._count(select(func.count()).select_from(Game))
        stats.available_games = await self._count(
            select(func.count()).select_from(Game).where(Game.is_available == True)  # noqa: E712
        )
        stats.on_sale_games = await self._count(
            select(func.count()).select_from(Game).where(Game.is_on_sale == True)  # noqa: E712
        )

        stats.total_orders = await self._count(select(func.count()).select_from(Order))

        rows = (
            await self._s.execute(
                select(Order.status, func.count().label("cnt")).select_from(Order).group_by(Order.status)
            )
        ).all()
        stats.orders_by_status = {
            (row.status.value if hasattr(row.status, "value") else str(row.status)): row.cnt for row in rows
        }

        stats.reviews_pending = await self._count(
            select(func.count()).select_from(GameReview).where(GameReview.is_approved == False)  # noqa: E712
        )

        stats.questions_pending = await self._count(
            select(func.count()).select_from(GameQuestion).where(GameQuestion.is_published == False)  # noqa: E712
        )

        stats.files_not_indexed = await self._count(
            select(func.count()).select_from(GameFile).where(GameFile.is_indexed == False)  # noqa: E712
        )

        stats.out_of_stock_positions = await self._count(
            select(func.count()).select_from(GameStock).where(GameStock.quantity <= GameStock.reserved)
        )

        return stats

    async def _count(self, query) -> int:
        result = await self._s.execute(query)
        return result.scalar() or 0
