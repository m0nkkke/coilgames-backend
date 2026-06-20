from models.user import UserRole
from sqladmin import ModelView


class BaseAdminView(ModelView):
    def is_accessible(self, request) -> bool:
        user = request.state.user
        return user.role in {UserRole.ADMIN, UserRole.MODERATOR, UserRole.REDACTOR}

    def can_create(self, request) -> bool:
        return request.state.user.role in {
            UserRole.ADMIN,
            UserRole.MODERATOR,
        }

    def can_edit(self, request) -> bool:
        return request.state.user.role in {
            UserRole.ADMIN,
            UserRole.REDACTOR,
        }

    def can_delete(self, request) -> bool:
        return request.state.user.role == UserRole.ADMIN
