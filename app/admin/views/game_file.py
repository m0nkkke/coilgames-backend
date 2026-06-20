import os
import uuid

from admin.views.base import BaseAdminView
from api.dependencies.s3dep import get_s3_service
from db.db_helper import db_helper
from markupsafe import Markup
from models.game_file import GameFile
from services.indexing_service import indexing_service
from sqladmin import action
from sqladmin.fields import FileField
from sqladmin.filters import AllUniqueStringValuesFilter
from starlette.requests import Request
from starlette.responses import RedirectResponse
from wtforms import SelectField


class GameFileAdmin(BaseAdminView, model=GameFile):
    name = "Файл игры"
    name_plural = "Файлы игр"
    icon = "fa-solid fa-file-pdf"

    CHUNK_EDITOR_URL = os.getenv("CHUNK_EDITOR_URL", "http://localhost:8002")

    column_list = [
        GameFile.file_id,
        GameFile.game_id,
        GameFile.filename,
        GameFile.file_type,
        GameFile.mime_type,
        GameFile.file_size,
        GameFile.is_indexed,
        GameFile.indexed_at,
        GameFile.created_at,
    ]
    column_formatters = {
        "file_id": lambda m, a: (
            Markup(
                f'<a href="{GameFileAdmin.CHUNK_EDITOR_URL}/?file_id={m.file_id}" '
                f'target="_blank" style="color:#6c8fff;font-weight:600">✎ Разметка</a>'
            )
            if m.is_indexed
            else Markup('<span style="color:#6b6f8a" title="Сначала индексируйте файл">○ не индексирован</span>')
        )
    }

    column_searchable_list = [GameFile.filename, GameFile.original_filename]
    column_sortable_list = [
        GameFile.file_id,
        GameFile.game_id,
        GameFile.file_type,
        GameFile.is_indexed,
        GameFile.created_at,
    ]
    column_filters = [
        AllUniqueStringValuesFilter(GameFile.file_type, "Тип файла"),
    ]
    form_excluded_columns = [
        GameFile.s3_path,
        GameFile.created_at,
        GameFile.updated_at,
        GameFile.mime_type,
        GameFile.file_size,
        GameFile.original_filename,
        GameFile.is_indexed,
        GameFile.indexed_at,
        GameFile.extracted_text_length,
    ]
    form_args = {
        "file_type": {
            "label": "Тип файла",
            "choices": [
                ("rules", "Правила"),
                ("manual", "Инструкция"),
                ("quick_guide", "Краткое руководство"),
                ("reference", "Справочник"),
                ("other", "Другое"),
            ],
        }
    }
    form_overrides = {
        "file_type": SelectField,
    }

    # Action: индексировать выбранные файлы

    @action(
        name="index_files",
        label="Индексировать",
        confirmation_message="Запустить индексацию выбранных файлов? Это может занять несколько минут.",
        add_in_detail=True,
        add_in_list=True,
    )
    async def index_files_action(self, request: Request):
        """
        Запускает индексацию выбранных файлов правил.
        Извлекает текст из PDF, разбивает на чанки, векторизует.
        """
        pks = request.query_params.getlist("pks")
        if not pks:
            return RedirectResponse(
                request.url_for("admin:list", identity="game-file"),
                status_code=302,
            )

        s3 = get_s3_service()
        results = []

        async for db in db_helper.session_getter():
            for pk in pks:
                from sqlalchemy import select

                result = await db.execute(select(GameFile).where(GameFile.file_id == int(pk)))
                file = result.scalar_one_or_none()

                if not file:
                    results.append(f"Файл {pk}: не найден")
                    continue

                if not file.is_rules_file:
                    results.append(f"Файл {pk} ({file.filename}): тип '{file.file_type}' не поддерживается для индексации")
                    continue

                index_result = await indexing_service.index_file(
                    db=db,
                    s3=s3,
                    file=file,
                )

                if index_result.success:
                    results.append(f"✓ {file.filename}: создано {index_result.chunks_created} чанков")
                elif index_result.needs_ocr:
                    results.append(f"⚠ {file.filename}: файл является сканом, текст не извлечён")
                else:
                    results.append(f"✗ {file.filename}: ошибка — {index_result.error}")

        request.session["flash"] = "\n".join(results)
        return RedirectResponse(
            request.url_for("admin:list", identity="gamefile"),
            status_code=302,
        )

    # Форма и загрузка файла

    async def scaffold_form(self, rules=None):
        form = await super().scaffold_form(rules)
        form.upload_file = FileField("PDF файл")
        return form

    async def on_model_change(self, data: dict, model: GameFile, is_created: bool, request) -> None:
        upload = data.pop("upload_file", None)

        game_raw = data.get("game")
        if game_raw is None:
            game_id = getattr(model, "game_id", None)
        elif hasattr(game_raw, "id"):
            game_id = game_raw.id
        else:
            game_id = int(game_raw)

        if upload and getattr(upload, "filename", None):
            content = await upload.read()
            if content:
                if upload.content_type != "application/pdf":
                    raise ValueError("Только PDF файлы разрешены")

                file_type = data.get("file_type") or getattr(model, "file_type", "manual")
                s3_path = f"game-files/{game_id}/{file_type}/{uuid.uuid4()}.pdf"

                s3 = get_s3_service()
                await s3.upload_file(content, s3_path, "application/pdf")

                data["s3_path"] = s3_path
                data["mime_type"] = "application/pdf"
                data["file_size"] = len(content)
                data["original_filename"] = upload.filename
                if not data.get("filename"):
                    data["filename"] = upload.filename

        if not data.get("s3_path") and not is_created:
            data["s3_path"] = model.s3_path
            data["mime_type"] = model.mime_type
            data["file_size"] = model.file_size
            data["original_filename"] = model.original_filename

    async def after_model_delete(self, model: GameFile, request) -> None:
        """При удалении файла чанки удалятся каскадно через БД, файл — из S3."""
        if model.s3_path:
            s3 = get_s3_service()
            try:
                await s3.delete_file(model.s3_path)
            except Exception:
                pass

    async def on_form_prefill(self, form, request, obj=None):
        if obj is None:
            game_id = request.query_params.get("game_id")
            if game_id and hasattr(form, "game"):
                form.game.data = int(game_id)

    allowed_roles = ("admin", "moderator")
    create_roles = ("admin", "moderator")
    edit_roles = ("admin", "moderator")
    delete_roles = ("admin",)
