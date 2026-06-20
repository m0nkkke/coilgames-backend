from admin.views.base import BaseAdminView
from admin.widgets.field import ReadOnlyField
from api.dependencies.s3dep import get_s3_service
from crud.games.game import game_crud
from crud.games.game_review import game_review_crud
from db.db_helper import db_helper
from markupsafe import Markup
from models.game_review import GameReview
from sqladmin.filters import BooleanFilter, OperationColumnFilter
from sqlalchemy.orm import selectinload


class GameReviewAdmin(BaseAdminView, model=GameReview):
    name = "Отзыв"
    name_plural = "Отзывы"
    icon = "fa-solid fa-star"

    column_list = [
        GameReview.review_id,
        GameReview.game_id,
        GameReview.user_id,
        GameReview.author_name,
        GameReview.rating,
        GameReview.title,
        GameReview.is_approved,
        GameReview.created_at,
    ]

    column_details_list = [
        GameReview.review_id,
        GameReview.game_id,
        GameReview.user_id,
        GameReview.author_name,
        GameReview.rating,
        GameReview.title,
        GameReview.content,
        "images_preview",
        GameReview.is_approved,
        GameReview.created_at,
    ]

    column_labels = {
        "images_preview": "Изображения",
        GameReview.review_id: "ID",
        GameReview.game_id: "Игра",
        GameReview.user_id: "Пользователь",
        GameReview.author_name: "Автор",
        GameReview.rating: "Рейтинг",
        GameReview.title: "Заголовок",
        GameReview.content: "Содержание",
        GameReview.is_approved: "Одобрен",
        GameReview.created_at: "Дата",
    }

    column_searchable_list = [
        GameReview.title,
        GameReview.author_name,
        GameReview.content,
    ]
    column_sortable_list = [
        GameReview.review_id,
        GameReview.game_id,
        GameReview.rating,
        GameReview.is_approved,
        GameReview.created_at,
    ]
    column_filters = [
        BooleanFilter(GameReview.is_approved, "Одобрен"),
        OperationColumnFilter(GameReview.rating, "Рейтинг"),
        OperationColumnFilter(GameReview.game_id, "ID игры"),
    ]

    form_overrides = {
        "images_preview": ReadOnlyField,
        "created_at": ReadOnlyField,
        "content": ReadOnlyField,
        "author_name": ReadOnlyField,
        "rating": ReadOnlyField,
        "title": ReadOnlyField,
    }
    form_excluded_columns = [
        GameReview.reactions,
        GameReview.game,
        GameReview.user,
    ]

    form_args = {
        "rating": {
            "validators": [],
            "render_kw": {
                "min": 1,
                "max": 5,
                "type": "number",
            },
        },
        "game": {
            "render_kw": {"disabled": True},
        },
        "user": {
            "render_kw": {"disabled": True},
        },
    }

    column_formatters = {
        GameReview.is_approved: lambda model, attr: Markup(
            f"<span style='color:{'green' if model.is_approved else 'red'};font-weight:bold;'>"
            f"{'✓ Да' if model.is_approved else '✗ Нет'}</span>"
        ),
        GameReview.rating: lambda model, attr: Markup(
            "⭐" * (model.rating or 0) if model.rating else Markup("<span style='color:#999'>—</span>")
        ),
        GameReview.game_id: lambda model, attr: Markup(
            f"<a href='/admin/game/details/{model.game_id}'>{model.game.title if model.game else model.game_id}</a>"
        ),
        GameReview.user_id: lambda model, attr: Markup(
            f"<a href='/admin/user/details/{model.user_id}'>{model.user.email if model.user else model.user_id}</a>"
        ),
    }

    column_formatters_detail = {
        "images_preview": lambda model, attr: GameReviewAdmin._render_images(model),
        GameReview.is_approved: lambda model, attr: Markup(
            f"<span style='color:{'green' if model.is_approved else 'red'};font-weight:bold;'>"
            f"{'✓ Да' if model.is_approved else '✗ Нет'}</span>"
        ),
        GameReview.rating: lambda model, attr: Markup(
            "⭐" * (model.rating or 0) if model.rating else Markup("<span style='color:#999'>—</span>")
        ),
        GameReview.game_id: lambda model, attr: Markup(
            f"<a href='/admin/game/details/{model.game_id}'>{model.game.title if model.game else model.game_id}</a>"
        ),
        GameReview.user_id: lambda model, attr: Markup(
            f"<a href='/admin/user/details/{model.user_id}'>{model.user.email if model.user else '—'}</a>"
        ),
    }

    async def after_model_change(self, data: dict, model: GameReview, is_created: bool, request) -> None:
        """Пересчет рейтинга игры при любом изменении отзыва"""
        async with db_helper.session_factory() as session:
            avg_rating, review_count = await game_review_crud.calculate_average_rating(session, model.game_id)
            await game_crud.update_rating(session, model.game_id, avg_rating, review_count)

    async def after_model_delete(self, model: GameReview, request) -> None:
        """Персчет рейтинга при удалении отзыва"""
        async with db_helper.session_factory() as session:
            avg_rating, review_count = await game_review_crud.calculate_average_rating(session, model.game_id)
            await game_crud.update_rating(session, model.game_id, avg_rating, review_count)

    async def on_model_change(self, data: dict, model: GameReview, is_created: bool, request) -> None:
        if not is_created:
            data["game_id"] = model.game_id
            data["user_id"] = model.user_id
            data["rating"] = model.rating
            data["title"] = model.title
            data["content"] = model.content
            data["author_name"] = model.author_name
            data["created_at"] = model.created_at

        rating = data.get("rating")
        if rating is not None:
            try:
                if not (1 <= int(rating) <= 5):
                    raise ValueError("Рейтинг должен быть от 1 до 5")
            except (TypeError, ValueError):
                pass

    @staticmethod
    def _render_images(model: GameReview) -> Markup:
        images = getattr(model, "images", None)
        if not images:
            return Markup("<span style='color:#999'>нет фото</span>")

        s3 = get_s3_service()
        imgs = "".join(
            f"<div style='position:relative;display:inline-block;margin:4px;'>"
            f"<img src='{s3.get_public_url(img.url)}' "
            f"style='height:120px;width:120px;object-fit:cover;border-radius:6px;' />"
            f"<div style='position:absolute;bottom:0;left:0;right:0;padding:2px;"
            f"background:rgba(0,0,0,0.4);border-radius:0 0 6px 6px;'>"
            f"<button class='btn btn-sm delete-review-image-btn' "
            f"style='padding:1px 6px;font-size:12px;background:rgba(220,38,38,0.8);"
            f"color:white;border:none;border-radius:3px;width:100%' "
            f"data-url='/admin/image/delete?pks={img.id}'>🗑️</button>"
            f"</div>"
            f"</div>"
            for img in images
        )

        script = """
        <script>
        window.addEventListener('load', function() {
            document.querySelectorAll('.delete-review-image-btn').forEach(function(btn) {
                btn.addEventListener('click', function() {
                    var url = this.getAttribute('data-url');
                    if (!confirm('Удалить фото?')) return;
                    fetch(url, {method: 'DELETE'})
                        .then(function() { window.location.reload(); })
                        .catch(function() { alert('Ошибка удаления'); });
                });
            });
        });
        </script>
        """

        return Markup(f"<div style='display:flex;flex-wrap:wrap;'>{imgs}</div>{script}")

    # Добавить подгрузку images в details_query
    def details_query(self, request):
        return super().details_query(request).options(selectinload(GameReview.images))

    allowed_roles = ("admin", "moderator", "redactor")
    create_roles = ("admin",)
    edit_roles = ("admin", "moderator", "redactor")
    delete_roles = ("admin", "moderator")
