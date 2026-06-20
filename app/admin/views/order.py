from admin.views.base import BaseAdminView
from crud.order import order_crud
from db.db_helper import db_helper
from models.order import Order, OrderStatus
from schemas.order import OrderUpdateStatus
from sqladmin.filters import AllUniqueStringValuesFilter
from starlette.requests import Request


class OrderAdmin(BaseAdminView, model=Order):
    name = "Заказ"
    name_plural = "Заказы"
    icon = "fa-solid fa-bag-shopping"

    column_list = [
        Order.id,
        Order.order_number,
        Order.status,
        Order.customer_name,
        Order.customer_phone,
        Order.total_amount,
        Order.created_at,
    ]
    column_searchable_list = [
        Order.order_number,
        Order.customer_name,
        Order.customer_phone,
    ]
    column_sortable_list = [Order.id, Order.created_at, Order.total_amount]
    column_filters = [
        AllUniqueStringValuesFilter(Order.status, "Статус"),
    ]
    can_create = False

    allowed_roles = ("admin", "moderator")
    create_roles = ("admin",)
    edit_roles = ("admin", "moderator")
    delete_roles = ("admin",)

    async def update_model(self, request: Request, pk: str, data: dict):
        if self._get_user_role(request) not in self.edit_roles:
            raise PermissionError("Недостаточно прав для редактирования")

        pk = int(pk)
        new_status_raw = data.get("status")

        async with db_helper.session_factory() as db:
            order = await order_crud.get(db, pk)

            if order is None:
                raise ValueError(f"Заказ с id={pk} не найден")

            status_changed = new_status_raw is not None and OrderStatus(new_status_raw.lower()) != order.status

        if status_changed:
            data_without_status = {k: v for k, v in data.items() if k != "status"}

            if data_without_status:
                await super().update_model(request, str(pk), data_without_status)

            async with db_helper.session_factory() as db:
                updated_order = await order_crud.update_status(
                    db,
                    pk,
                    OrderUpdateStatus(
                        status=OrderStatus(new_status_raw.lower()),
                        admin_comment=data.get("admin_comment"),
                    ),
                )
            return updated_order
        else:
            return await super().update_model(request, str(pk), data)
