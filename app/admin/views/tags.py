from admin.views.base import BaseAdminView
from db.db_helper import db_helper
from models.tag import Tag
from services.slug_service import slug_service


class TagAdmin(BaseAdminView, model=Tag):
    name = "Тег"
    name_plural = "Теги"
    column_list = [Tag.id, Tag.name, Tag.slug]
    column_searchable_list = [Tag.name]

    form_excluded_columns = [Tag.slug]

    async def on_model_change(self, data, model, is_created, request):
        if name := data.get("name"):
            async with db_helper.session_factory() as session:
                data["slug"] = await slug_service.generate_unique_slug(
                    db=session,
                    model=Tag,
                    text=name,
                    exclude_id=None if is_created else model.id,
                )

    allowed_roles = ("admin", "moderator")
    create_roles = ("admin",)
    edit_roles = ("admin", "moderator")
    delete_roles = ("admin",)
