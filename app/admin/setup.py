from pathlib import Path

from admin.auth import AdminAuth
from admin.views.category import CategoryAdmin
from admin.views.game import GameAdmin
from admin.views.game_file import GameFileAdmin
from admin.views.game_question import GameQuestionAdmin
from admin.views.game_review import GameReviewAdmin
from admin.views.game_stock import GameStockAdmin
from admin.views.image import ImageAdmin
from admin.views.order import OrderAdmin
from admin.views.review_reaction import ReviewReactionAdmin
from admin.views.store import StoreAdmin
from admin.views.tags import TagAdmin
from admin.views.user import UserAdmin
from core.config import settings
from db.db_helper import db_helper
from fastapi import FastAPI
from sqladmin import Admin
from sqladmin.authentication import login_required
from starlette.requests import Request
from starlette.responses import Response


class CoilGamesAdmin(Admin):
    @login_required
    async def index(self, request: Request) -> Response:
        from admin.dashboard_repository import DashboardRepository

        async with db_helper.session_factory() as session:
            stats = await DashboardRepository(session).get_stats()

        role = request.session.get("admin_role", "")
        return await self.templates.TemplateResponse(request, "sqladmin/index.html", {"stats": stats, "role": role})


def setup_admin(app: FastAPI) -> None:
    authentication_backend = AdminAuth(secret_key=settings.admin.secret_key)

    admin = CoilGamesAdmin(
        app=app,
        engine=db_helper.engine,
        authentication_backend=authentication_backend,
        title="CoilGames ADMIN",
        base_url="/admin",
        templates_dir=str(Path(__file__).parent / "templates"),
    )

    admin.add_view(UserAdmin)
    admin.add_view(GameAdmin)
    admin.add_view(ImageAdmin)
    admin.add_view(CategoryAdmin)
    admin.add_view(TagAdmin)
    admin.add_view(GameFileAdmin)
    admin.add_view(GameStockAdmin)
    admin.add_view(StoreAdmin)
    admin.add_view(OrderAdmin)
    admin.add_view(GameReviewAdmin)
    admin.add_view(ReviewReactionAdmin)
    admin.add_view(GameQuestionAdmin)
