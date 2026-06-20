from admin.views.base import BaseAdminView
from admin.widgets.field import ReadOnlyField
from db.db_helper import db_helper
from models.store import Store
from services.slug_service import slug_service
from sqladmin.filters import BooleanFilter


class StoreAdmin(BaseAdminView, model=Store):
    name = "Магазин"
    name_plural = "Магазины"
    icon = "fa-solid fa-store"

    column_list = [Store.id, Store.name, Store.city, Store.address, Store.is_active]
    column_searchable_list = [Store.name, Store.city]
    column_filters = [
        BooleanFilter(Store.is_active, "Активен"),
        BooleanFilter(Store.is_pickup_available, "Самовывоз"),
    ]

    form_excluded_columns = [Store.slug]

    form_overrides = {
        "created_at": ReadOnlyField,
        "updated_at": ReadOnlyField,
    }

    async def on_model_change(self, data, model, is_created, request):
        if name := data.get("name"):
            async with db_helper.session_factory() as session:
                data["slug"] = await slug_service.generate_unique_slug(
                    db=session,
                    model=Store,
                    text=name,
                    exclude_id=None if is_created else model.id,
                )

    allowed_roles = ("admin", "moderator")
    create_roles = ("admin",)
    edit_roles = ("admin",)
    delete_roles = ("admin",)
