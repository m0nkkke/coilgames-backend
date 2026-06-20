from db.db_helper import db_helper
from models.user import User
from sqladmin import ModelView
from sqlalchemy import select
from starlette.requests import Request


class BaseAdminView(ModelView):
    """Базовый класс для всех admin views с доступом к сессии"""

    async def _get_current_user(self, request: Request) -> User | None:
        admin_id = request.session.get("admin_id")
        if not admin_id:
            return None

        async with db_helper.session_factory() as session:
            result = await session.execute(select(User).where(User.id == int(admin_id)))

            return result.scalar_one_or_none()

    allowed_roles: tuple = ("admin", "moderator", "redactor")

    def _get_user_role(self, request: Request) -> str | None:
        return request.session.get("admin_role")

    def is_accessible(self, request: Request) -> bool:
        return self._get_user_role(request) in self.allowed_roles

    create_roles: tuple = ("admin",)
    edit_roles: tuple = ("admin", "moderator")
    delete_roles: tuple = ("admin",)

    async def insert_model(self, request: Request, data: dict):
        if self._get_user_role(request) not in self.create_roles:
            raise PermissionError("Недостаточно прав для создания")

        return await super().insert_model(request, data)

    async def update_model(self, request: Request, pk, data: dict):
        if self._get_user_role(request) not in self.edit_roles:
            raise PermissionError("Недостаточно прав для редактирования")

        return await super().update_model(request, pk, data)

    async def delete_model(self, request: Request, pk):
        if self._get_user_role(request) not in self.delete_roles:
            raise PermissionError("Недостаточно прав для удаления")

        return await super().delete_model(request, pk)
