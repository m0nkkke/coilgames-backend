from admin.views.base import BaseAdminView
from models.user import User
from sqladmin.filters import AllUniqueStringValuesFilter, BooleanFilter


class UserAdmin(BaseAdminView, model=User):
    name = "Пользователь"
    name_plural = "Пользователи"
    icon = "fa-solid fa-users"

    column_list = [
        User.id,
        User.email,
        User.display_name,
        User.role,
        User.is_active,
        User.is_superuser,
        User.is_verified,
        User.created_at,
    ]
    column_searchable_list = [User.email, User.display_name]
    column_sortable_list = [User.id, User.created_at, User.role]
    column_filters = [
        BooleanFilter(User.is_active, "Активен"),
        BooleanFilter(User.is_superuser, "Суперпользователь"),
        AllUniqueStringValuesFilter(User.role, "Роль"),
    ]

    form_excluded_columns = [User.hashed_password]

    can_create = False

    allowed_roles = ("admin", "moderator")
    edit_roles = ("admin",)
    delete_roles = ("admin",)
