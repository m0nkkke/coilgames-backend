from admin.views.base import BaseAdminView
from db.db_helper import db_helper
from models.category import Category
from services.slug_service import slug_service


class CategoryAdmin(BaseAdminView, model=Category):
    name = "Категория"
    name_plural = "Категории"
    column_list = [Category.id, Category.name, Category.slug, Category.parent_id]
    column_searchable_list = [Category.name]

    form_excluded_columns = [Category.slug]

    async def on_model_change(self, data, model, is_created, request):
        if name := data.get("name"):
            async with db_helper.session_factory() as session:
                data["slug"] = await slug_service.generate_unique_slug(
                    db=session,
                    model=Category,
                    text=name,
                    exclude_id=None if is_created else model.id,
                )

    allowed_roles = ("admin", "moderator")
    create_roles = ("admin",)
    edit_roles = ("admin", "moderator")
    delete_roles = ("admin",)
