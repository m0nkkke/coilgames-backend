from admin.views.base import BaseAdminView
from admin.widgets.field import ReadOnlyField
from markupsafe import Markup
from models.review_reaction import ReviewReaction
from sqladmin.filters import BooleanFilter, OperationColumnFilter


class ReviewReactionAdmin(BaseAdminView, model=ReviewReaction):
    name = "Реакция на отзыв"
    name_plural = "Реакции на отзывы"
    icon = "fa-solid fa-thumbs-up"

    column_list = [
        ReviewReaction.reaction_id,
        ReviewReaction.review_id,
        ReviewReaction.user_id,
        ReviewReaction.is_like,
        ReviewReaction.created_at,
    ]
    column_sortable_list = [
        ReviewReaction.reaction_id,
        ReviewReaction.review_id,
        ReviewReaction.user_id,
        ReviewReaction.created_at,
    ]
    column_filters = [
        BooleanFilter(ReviewReaction.is_like, "Лайк"),
        OperationColumnFilter(ReviewReaction.review_id, "ID отзыва"),
    ]

    form_overrides = {
        "created_at": ReadOnlyField,
    }

    column_labels = {
        ReviewReaction.reaction_id: "ID",
        ReviewReaction.review_id: "Отзыв",
        ReviewReaction.user_id: "Пользователь",
        ReviewReaction.is_like: "Тип",
        ReviewReaction.created_at: "Дата",
    }

    column_formatters = {
        ReviewReaction.is_like: lambda model, attr: Markup(
            "<span style='color:green;'>👍 Лайк</span>" if model.is_like else "<span style='color:red;'>👎 Дизлайк</span>"
        ),
    }

    can_create = False

    allowed_roles = ("admin", "moderator", "redactor")
    create_roles = ("admin",)
    edit_roles = ("admin",)
    delete_roles = ("admin",)
