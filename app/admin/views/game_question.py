from admin.views.base import BaseAdminView
from markupsafe import Markup
from models.game_question import GameQuestion
from sqladmin.filters import BooleanFilter, OperationColumnFilter
from sqlalchemy.orm import selectinload


class GameQuestionAdmin(BaseAdminView, model=GameQuestion):
    name = "Вопрос"
    name_plural = "Вопросы и ответы"
    icon = "fa-solid fa-circle-question"

    column_list = [
        "content_preview",
        GameQuestion.question_id,
        GameQuestion.game_id,
        GameQuestion.content_type,
        GameQuestion.author_name,
        GameQuestion.is_published,
        GameQuestion.is_official,
        GameQuestion.created_at,
    ]

    column_details_list = [
        "thread_view",
        GameQuestion.question_id,
        GameQuestion.game_id,
        GameQuestion.parent_id,
        GameQuestion.user_id,
        GameQuestion.author_name,
        GameQuestion.content_type,
        GameQuestion.content,
        GameQuestion.is_published,
        GameQuestion.is_official,
        GameQuestion.created_at,
    ]

    column_labels = {
        "content_preview": "Текст",
        "thread_view": "Тред",
        GameQuestion.question_id: "ID",
        GameQuestion.game_id: "Игра",
        GameQuestion.parent_id: "Родитель",
        GameQuestion.user_id: "Пользователь",
        GameQuestion.author_name: "Автор",
        GameQuestion.content_type: "Тип",
        GameQuestion.content: "Текст",
        GameQuestion.is_published: "Опубликован",
        GameQuestion.is_official: "Официальный",
        GameQuestion.created_at: "Дата",
    }

    column_searchable_list = [GameQuestion.content, GameQuestion.author_name]
    column_sortable_list = [
        GameQuestion.question_id,
        GameQuestion.game_id,
        GameQuestion.is_published,
        GameQuestion.is_official,
        GameQuestion.created_at,
    ]
    column_filters = [
        BooleanFilter(GameQuestion.is_published, "Опубликован"),
        BooleanFilter(GameQuestion.is_official, "Официальный"),
        OperationColumnFilter(GameQuestion.game_id, "ID игры"),
    ]

    form_excluded_columns = [
        GameQuestion.game,
        GameQuestion.user,
        GameQuestion.parent,
        GameQuestion.replies,
    ]

    column_formatters = {
        "content_preview": lambda model, attr: GameQuestionAdmin._render_content_preview(model),
        GameQuestion.is_published: lambda model, attr: Markup(
            f"<span style='color:{'green' if model.is_published else 'red'};font-weight:bold;'>"
            f"{'✓' if model.is_published else '✗'}</span>"
        ),
        GameQuestion.is_official: lambda model, attr: Markup(
            f"<span style='color:#f59e0b;font-weight:bold;'>{'★ Да' if model.is_official else '—'}</span>"
        ),
        GameQuestion.content_type: lambda model, attr: GameQuestionAdmin._render_type_badge(model),
    }

    column_formatters_detail = {
        "thread_view": lambda model, attr: GameQuestionAdmin._render_thread(model),
        GameQuestion.is_published: lambda model, attr: Markup(
            f"<span style='color:{'green' if model.is_published else 'red'};font-weight:bold;'>"
            f"{'✓ Да' if model.is_published else '✗ Нет'}</span>"
        ),
        GameQuestion.is_official: lambda model, attr: Markup(
            f"<span style='color:#f59e0b;font-weight:bold;'>{'★ Официальный' if model.is_official else '—'}</span>"
        ),
        GameQuestion.game_id: lambda model, attr: Markup(
            f"<a href='/admin/game/details/{model.game_id}'>{model.game.title if model.game else model.game_id}</a>"
        ),
    }

    @staticmethod
    def _render_content_preview(model: GameQuestion) -> Markup:
        """Контент с отступом для ответов"""
        text = (model.content or "")[:40]
        if len(model.content or "") > 40:
            text += "…"

        if model.parent_id:
            # Ответ
            return Markup(
                f"<span style='margin-left:24px;color:#6b7280;'>↳ </span>"
                f"<span style='color:#9ca3af;font-style:italic;'>{text}</span>"
            )
        else:
            # Вопрос
            return Markup(f"<span style='font-weight:600;'>❓ {text}</span>")

    @staticmethod
    def _render_type_badge(model: GameQuestion) -> Markup:
        if model.content_type == "question":
            return Markup(
                "<span style='background:#dbeafe;color:#1d4ed8;padding:2px 8px;border-radius:4px;font-size:12px;'>вопрос</span>"
            )
        elif model.content_type == "answer":
            color = "#d1fae5;color:#065f46" if model.is_official else "#f3f4f6;color:#374151"
            label = "★ ответ" if model.is_official else "ответ"
            return Markup(f"<span style='background:{color};padding:2px 8px;border-radius:4px;font-size:12px;'>{label}</span>")
        return Markup(f"<span style='color:#9ca3af;'>{model.content_type or '—'}</span>")

    @staticmethod
    def _render_thread(model: GameQuestion) -> Markup:
        """Рендер треда — если это вопрос, показываем его с ответами"""
        if model.parent_id:
            # Это ответ — показываем ссылку на родительский вопрос
            return Markup(
                f"<span style='color:#6b7280;'>Ответ на вопрос </span>"
                f"<a href='/admin/game-question/details/{model.parent_id}'>#{model.parent_id}</a>"
            )

        replies = getattr(model, "replies", [])
        if not replies:
            return Markup("<span style='color:#9ca3af;'>Ответов пока нет</span>")

        rows = "".join(
            f"<tr style='background:{'#f0fdf4' if r.is_official else 'white'};'>"
            f"<td style='padding:8px;color:#6b7280;'>#{r.question_id}</td>"
            f"<td style='padding:8px;'>"
            f"{'<span style="color:#f59e0b;">★</span> ' if r.is_official else ''}"
            f"<a href='/admin/game-question/details/{r.question_id}'>{(r.content or '')[:100]}</a>"
            f"</td>"
            f"<td style='padding:8px;'>{r.author_name or '—'}</td>"
            f"<td style='padding:8px;'>"
            f"<span style='color:{'green' if r.is_published else 'red'};'>{'✓' if r.is_published else '✗'}</span>"  # noqa: E501
            f"</td>"
            f"<td style='padding:8px;'>{r.created_at.strftime('%d.%m.%Y') if r.created_at else '—'}</td>"
            f"</tr>"
            for r in replies
        )

        return Markup(
            f"<table style='width:100%;border-collapse:collapse;'>"
            f"<thead><tr style='background:#f9fafb;'>"
            f"<th style='padding:8px;text-align:left;width:60px;'>ID</th>"
            f"<th style='padding:8px;text-align:left;'>Ответ</th>"
            f"<th style='padding:8px;text-align:left;'>Автор</th>"
            f"<th style='padding:8px;text-align:left;'>Статус</th>"
            f"<th style='padding:8px;text-align:left;'>Дата</th>"
            f"</tr></thead>"
            f"<tbody>{rows}</tbody>"
            f"</table>"
        )

    def list_query(self, request):
        return super().list_query(request).options(selectinload(GameQuestion.replies))

    def details_query(self, request):
        return (
            super()
            .details_query(request)
            .options(
                selectinload(GameQuestion.replies),
                selectinload(GameQuestion.game),
            )
        )

    allowed_roles = ("admin", "moderator", "redactor")
    create_roles = ("admin", "moderator")
    edit_roles = ("admin", "moderator", "redactor")
    delete_roles = ("admin", "moderator")
