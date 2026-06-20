import uuid

from admin.views.base import BaseAdminView
from api.dependencies.s3dep import get_s3_service
from markupsafe import Markup
from models.image import Image, ImageEntityType
from sqladmin.filters import AllUniqueStringValuesFilter, BooleanFilter
from wtforms import FileField


class ImageAdmin(BaseAdminView, model=Image):
    name = "Изображение"
    name_plural = "Изображения"
    icon = "fa-solid fa-image"

    column_list = [
        "preview",
        Image.id,
        Image.entity_type,
        Image.entity_id,
        Image.alt_text,
        Image.is_primary,
        Image.weight,
    ]
    column_labels = {"preview": "Фото"}
    column_sortable_list = [Image.id, Image.entity_id, Image.weight, Image.is_primary]
    column_filters = [
        AllUniqueStringValuesFilter(Image.entity_type, "Тип сущности"),
        BooleanFilter(Image.is_primary, "Главное"),
    ]

    form_excluded_columns = [Image.url, Image.created_at]

    form_extra_fields = {
        "upload_file": FileField("Файл изображения"),
    }

    column_formatters = {
        "preview": lambda model, attr: ImageAdmin._render(model),
    }
    column_formatters_detail = {
        "preview": lambda model, attr: ImageAdmin._render(model, size=200),
    }

    @staticmethod
    def _render(model: Image, size: int = 60) -> Markup:
        if not model.url:
            return Markup("<span style='color:#999'>—</span>")
        s3 = get_s3_service()
        url = model.url if model.url.startswith("http") else s3.get_public_url(model.url)
        return Markup(f'<img src="{url}" style="height:{size}px;width:{size}px;object-fit:cover;border-radius:6px;" />')

    async def scaffold_form(self, rules=None):
        form = await super().scaffold_form(rules)
        form.upload_file = FileField("Файл изображения")
        return form

    async def on_model_change(self, data: dict, model: Image, is_created: bool, request) -> None:
        upload = data.pop("upload_file", None)

        if upload and getattr(upload, "filename", None):
            entity_type = data.get("entity_type") or getattr(model, "entity_type", None)
            entity_id = data.get("entity_id") or getattr(model, "entity_id", None)

            # entity_type может прийти как строка "game" или как ImageEntityType
            if isinstance(entity_type, str):
                entity_type = ImageEntityType(entity_type)

            content = await upload.read()  # await — это корутина
            if content:
                ext = upload.filename.rsplit(".", 1)[-1] if "." in upload.filename else "jpg"
                object_name = f"images/{entity_type.value}/{entity_id}/{uuid.uuid4()}.{ext}"

                s3 = get_s3_service()
                await s3.upload_file(content, object_name, getattr(upload, "content_type", "image/jpeg") or "image/jpeg")
                data["url"] = object_name

        if not data.get("url") and not is_created:
            data["url"] = model.url

    async def after_model_delete(self, model: Image, request) -> None:
        if model.url and not model.url.startswith("http"):
            s3 = get_s3_service()
            try:
                await s3.delete_file(model.url)
            except Exception:
                pass

    async def on_form_prefill(self, form, request, obj=None):
        if obj is None:
            entity_id = request.query_params.get("entity_id")
            entity_type = request.query_params.get("entity_type")
            if entity_id and hasattr(form, "entity_id"):
                form.entity_id.data = int(entity_id)
            if entity_type and hasattr(form, "entity_type"):
                form.entity_type.data = entity_type

    allowed_roles = ("admin", "moderator")
    create_roles = ("admin", "moderator")
    edit_roles = ("admin", "moderator")
    delete_roles = ("admin", "moderator")
