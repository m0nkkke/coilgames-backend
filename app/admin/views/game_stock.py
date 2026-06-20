from admin.views.base import BaseAdminView
from admin.widgets.field import ReadOnlyField
from models.game_stock import GameStock
from sqladmin.filters import OperationColumnFilter


class GameStockAdmin(BaseAdminView, model=GameStock):
    name = "Остаток"
    name_plural = "Остатки"
    icon = "fa-solid fa-warehouse"

    column_list = [
        GameStock.id,
        GameStock.game_id,
        GameStock.store_id,
        GameStock.quantity,
        GameStock.reserved,
        "available",
        GameStock.updated_at,
    ]
    column_labels = {"available": "Доступно"}
    column_sortable_list = [GameStock.game_id, GameStock.store_id, GameStock.quantity]
    column_filters = [
        OperationColumnFilter(GameStock.quantity, "Количество"),
        OperationColumnFilter(GameStock.store_id, "Магазин ID"),
    ]

    form_overrides = {
        "created_at": ReadOnlyField,
        "updated_at": ReadOnlyField,
    }
    form_excluded_columns = [GameStock.created_at, GameStock.updated_at]

    column_formatters = {
        "available": lambda model, attr: model.available,
    }

    async def on_form_prefill(self, form, request, obj=None):
        if obj is None:
            game_id = request.query_params.get("game_id")
            if game_id and hasattr(form, "game_id"):
                form.game_id.data = int(game_id)

    allowed_roles = ("admin", "moderator")
    create_roles = ("admin", "moderator")
    edit_roles = ("admin", "moderator")
    delete_roles = ("admin", "moderator")
