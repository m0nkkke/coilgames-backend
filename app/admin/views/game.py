from admin.views.base import BaseAdminView
from api.dependencies.s3dep import get_s3_service
from db.db_helper import db_helper
from markupsafe import Markup
from models.game import Game
from models.game_stock import GameStock
from services.slug_service import slug_service
from sqladmin.filters import BooleanFilter
from sqlalchemy.orm import selectinload


class GameAdmin(BaseAdminView, model=Game):
    name = "Игра"
    name_plural = "Игры"
    icon = "fa-solid fa-gamepad"

    column_list = [
        "image_preview",
        Game.id,
        Game.title,
        Game.base_price,
        Game.is_available,
        Game.is_on_sale,
        Game.average_rating,
    ]

    form_excluded_columns = [Game.slug, "stocks", "review_count", "embedding"]

    column_details_list = [
        "image_preview",
        "files_link",
        "stocks_link",
        Game.id,
        Game.title,
        Game.slug,
        Game.sku,
        Game.short_description,
        Game.full_description,
        Game.base_price,
        Game.sale_price,
        Game.is_on_sale,
        Game.is_available,
        Game.average_rating,
        Game.review_count,
        Game.publisher,
        Game.isbn,
        Game.min_players,
        Game.max_players,
        Game.average_time_playing,
        Game.is_for_kids,
        Game.difficulty_level,
        Game.created_at,
        Game.updated_at,
    ]

    column_searchable_list = [Game.title, Game.sku]
    column_sortable_list = [Game.id, Game.base_price, Game.average_rating, Game.created_at]
    column_filters = [
        BooleanFilter(Game.is_available, "В наличии"),
        BooleanFilter(Game.is_on_sale, "Распродажа"),
        BooleanFilter(Game.is_for_kids, "Для детей"),
    ]

    column_formatters = {
        "image_preview": lambda model, attr: GameAdmin._render_preview(model),
    }
    column_labels = {
        "image_preview": "Фото",
        "files_link": "Файлы",
        "stocks_link": "Остатки по магазинам",
    }
    column_formatters_detail = {
        "image_preview": lambda model, attr: GameAdmin._render_gallery(model),
        "files_link": lambda model, attr: GameAdmin._render_files(model),
        "stocks_link": lambda model, attr: GameAdmin._render_stocks(model),
    }

    async def on_model_change(self, data, model, is_created, request):
        if title := data.get("title"):
            async with db_helper.session_factory() as session:
                data["slug"] = await slug_service.generate_unique_slug(
                    db=session,
                    model=Game,
                    text=title,
                    exclude_id=None if is_created else model.id,
                )

    @staticmethod
    def _render_preview(model: Game) -> Markup:
        images = getattr(model, "images", None)
        if not images:
            return Markup("<span style='color:#999'>—</span>")
        s3 = get_s3_service()
        primary = next((img for img in images if img.is_primary), images[0])
        url = s3.get_public_url(primary.url)
        return Markup(f'<img src="{url}" style="height:60px;width:60px;object-fit:cover;border-radius:6px;" />')

    @staticmethod
    def _render_gallery(model: Game) -> Markup:
        images = getattr(model, "images", None)
        s3 = get_s3_service()

        if not images:
            return Markup(
                f"<span style='color:#999'>нет изображений</span> "
                f"<a href='/admin/image/create?entity_id={model.id}&entity_type=game' class='btn btn-sm btn-primary'>+ Добавить</a>"
            )

        imgs = "".join(
            f"<div style='position:relative;display:inline-block;margin:4px;'>"
            f"<img src='{s3.get_public_url(img.url)}' "
            f"style='height:120px;width:120px;object-fit:cover;border-radius:6px;' />"
            f"<div style='position:absolute;bottom:0;left:0;right:0;display:flex;gap:2px;padding:2px;background:rgba(0,0,0,0.4);border-radius:0 0 6px 6px;'>"
            f"{'<span style="background:#f59e0b;color:white;font-size:10px;padding:1px 4px;border-radius:3px;">★</span>' if img.is_primary else ''}"
            f"<button class='btn btn-sm delete-image-btn' "
            f"style='padding:1px 6px;font-size:12px;background:rgba(220,38,38,0.8);color:white;border:none;border-radius:3px;' "
            f"data-url='/admin/image/delete?pks={img.id}' "
            f"data-name='{img.alt_text or img.id}'>🗑️</button>"
            f"</div>"
            f"</div>"
            for img in images
        )

        script = """
        <script>
        window.addEventListener('load', function() {
            document.querySelectorAll('.delete-image-btn').forEach(function(btn) {
                btn.addEventListener('click', function() {
                    var url = this.getAttribute('data-url');
                    var name = this.getAttribute('data-name');
                    if (!confirm('Удалить изображение ' + name + '?')) return;
                    fetch(url, {method: 'DELETE'})
                        .then(function(r) { window.location.reload(); })
                        .catch(function(e) { alert('Ошибка удаления'); });
                });
            });
        });
        </script>
        """

        create_url = f"/admin/image/create?entity_id={model.id}&entity_type=game"
        return Markup(
            f"<div style='display:flex;flex-wrap:wrap;'>{imgs}</div>"
            f"<a href='{create_url}' class='btn btn-sm btn-primary mt-2'>+ Добавить фото</a>"
            f"{script}"
        )

    @staticmethod
    def _render_files(model: Game) -> Markup:
        files = getattr(model, "files", None)

        if not files:
            return Markup(
                f"<span style='color:#999'>нет файлов</span> "
                f"<a href='/admin/game-file/create?game_id={model.id}' class='btn btn-sm btn-primary'>+ Добавить</a>"
            )

        rows = "".join(
            f"<tr>"
            f"<td>{f.filename}</td>"
            f"<td>{f.file_type}</td>"
            f"<td>{round(f.file_size / 1024, 1)} KB</td>"
            f"<td style='white-space:nowrap'>"
            f"<a href='{get_s3_service().get_public_url(f.s3_path)}' target='_blank' class='btn btn-sm'>⬇️</a>"
            f"<a href='/admin/game-file/edit/{f.file_id}' class='btn btn-sm'>✏️</a>"
            f"<button class='btn btn-sm btn-danger delete-file-btn' "
            f"data-url='/admin/game-file/delete?pks={f.file_id}' "
            f"data-name='{f.filename}'>🗑️</button>"
            f"</td>"
            f"</tr>"
            for f in files
        )

        script = """
        <script>
        window.addEventListener('load', function() {
            document.querySelectorAll('.delete-file-btn').forEach(function(btn) {
                btn.addEventListener('click', function() {
                    var url = this.getAttribute('data-url');
                    var name = this.getAttribute('data-name');
                    if (!confirm('Удалить файл ' + name + '?')) return;
                    fetch(url, {method: 'DELETE'})
                        .then(function(r) { window.location.reload(); })
                        .catch(function(e) { alert('Ошибка удаления'); });
                });
            });
        });
        </script>
        """

        return Markup(
            f"<div style='max-width:600px;overflow-x:auto;'>"
            f"<table class='table table-sm table-bordered' style='width:100%;table-layout:fixed;'>"
            f"<colgroup>"
            f"<col style='width:40%'>"
            f"<col style='width:18%'>"
            f"<col style='width:15%'>"
            f"<col style='width:27%'>"
            f"</colgroup>"
            f"<thead class='table-light'>"
            f"<tr><th>Файл</th><th>Тип</th><th>Размер</th><th></th></tr>"
            f"</thead>"
            f"<tbody>{rows}</tbody>"
            f"</table>"
            f"<a href='/admin/game-file/list' class='btn btn-sm mt-1'>Все файлы →</a>"
            f"<a href='/admin/game-file/create?game_id={model.id}' class='btn btn-sm btn-primary mt-1'>+ Добавить файл</a>"
            f"</div>"
            f"{script}"
        )

    @staticmethod
    def _render_stocks(model: Game) -> Markup:
        stocks = getattr(model, "stocks", None)
        if not stocks:
            return Markup(
                f"<span style='color:#999'>нет остатков</span> "
                f"<a href='/admin/game-stock/create?game_id={model.id}' class='btn btn-sm btn-primary'>+ Добавить</a>"
            )

        rows = "".join(
            f"<tr>"
            f"<td>{s.store.name if s.store else s.store_id}</td>"
            f"<td style='text-align:center'>{s.quantity}</td>"
            f"<td style='text-align:center'>{s.reserved}</td>"
            f"<td style='text-align:center'>{s.available}</td>"
            f"<td><a href='/admin/game-stock/edit/{s.id}' class='btn btn-sm'>✏️</a></td>"
            f"</tr>"
            for s in stocks
        )

        return Markup(
            f"<div style='max-width:600px;overflow-x:auto;'>"
            f"<table class='table table-sm table-bordered' style='width:100%;table-layout:fixed;'>"
            f"<colgroup>"
            f"<col style='width:45%'>"
            f"<col style='width:13%'>"
            f"<col style='width:13%'>"
            f"<col style='width:13%'>"
            f"<col style='width:16%'>"
            f"</colgroup>"
            f"<thead class='table-light'>"
            f"<tr><th>Магазин</th><th>Всего</th><th>Резерв</th><th>Доступно</th><th></th></tr>"
            f"</thead>"
            f"<tbody>{rows}</tbody>"
            f"</table>"
            f"<a href='/admin/game-stock/list' class='btn btn-sm mt-1'>Все остатки →</a>"
            f"<a href='/admin/game-stock/create?game_id={model.id}' class='btn btn-sm btn-primary mt-1'>+ Добавить остаток</a>"
            f"</div>"
        )

    def list_query(self, request):
        return (
            super()
            .list_query(request)
            .options(
                selectinload(Game.images),
                selectinload(Game.categories),
                selectinload(Game.tags),
            )
        )

    def details_query(self, request):
        return (
            super()
            .details_query(request)
            .options(
                selectinload(Game.images),
                selectinload(Game.files),
                selectinload(Game.stocks).selectinload(GameStock.store),
                selectinload(Game.categories),
                selectinload(Game.tags),
            )
        )

    allowed_roles = ("admin", "moderator")
    create_roles = ("admin", "moderator")
    edit_roles = ("admin", "moderator")
    delete_roles = ("admin",)
