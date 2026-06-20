from typing import Annotated

from api.dependencies.cart_session import get_current_user_id, get_session_id, get_user_or_session
from core.auth.fastapi_users import current_user
from core.config import settings
from core.exceptions import NotFoundException
from crud.cart import cart_crud
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, HTTPException, Request, status
from models.user import User
from schemas.cart import CartItemCreate, CartItemUpdate, CartSummary, CartWithItemsResponse
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(
    prefix=settings.api.v1.carts,
    tags=["carts"],
)


@router.get("/")
async def get_cart(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user_session: Annotated[tuple[int | None, str | None], Depends(get_user_or_session)] = None,
):
    user_id, session_id = user_session
    return await cart_crud.get_or_create_cart(db, user_id=user_id, session_id=session_id)


@router.get("/summary", response_model=CartSummary, summary="Получить сводку по корзине")
async def get_cart_summary(
    request: Request,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user_id: int | None = Depends(get_current_user_id),
    session_id: str = Depends(get_session_id),
):
    cart = await cart_crud.get_or_create_cart(db, user_id, session_id)
    return CartSummary(total_items=cart.total_items, total_amount=cart.total_amount, items_count=len(cart.items))


@router.post(
    "/items", response_model=CartWithItemsResponse, status_code=status.HTTP_201_CREATED, summary="Добавить товар в корзину"
)
async def add_item_to_cart(
    data: CartItemCreate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user_session: Annotated[tuple[int | None, str | None], Depends(get_user_or_session)] = None,
):
    user_id, session_id = user_session
    cart = await cart_crud.get_or_create_cart(db, user_id, session_id)
    await cart_crud.add_item(db, cart.id, data)
    return await cart_crud.get_cart(db, cart.id)


@router.put("/items/{item_id}", response_model=CartWithItemsResponse, summary="Обновить количество товара")
async def update_cart_item(
    item_id: int,
    data: CartItemUpdate,
    request: Request,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user_id: int | None = Depends(get_current_user_id),
    session_id: str = Depends(get_session_id),
):
    await cart_crud.update_item(db, item_id, data)
    return await cart_crud.get_or_create_cart(db, user_id, session_id)


@router.delete("/items/{item_id}", response_model=CartWithItemsResponse, summary="Удалить товар из корзины")
async def remove_item_from_cart(
    item_id: int,
    request: Request,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user_id: int | None = Depends(get_current_user_id),
    session_id: str = Depends(get_session_id),
):
    success = await cart_crud.remove_item(db, item_id)
    if not success:
        raise NotFoundException(f"Позиция корзины с ID {item_id} не найдена")

    return await cart_crud.get_or_create_cart(db, user_id, session_id)


@router.delete("/", response_model=dict, summary="Очистить корзину")
async def clear_cart(
    request: Request,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user_id: int | None = Depends(get_current_user_id),
    session_id: str = Depends(get_session_id),
):
    cart = await cart_crud.get_or_create_cart(db, user_id, session_id)
    await cart_crud.clear_cart(db, cart.id)
    return {"message": "Cart cleared successfully"}


@router.post("/validate", response_model=dict, summary="Проверить корзину")
async def validate_cart(
    request: Request,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user_id: int | None = Depends(get_current_user_id),
    session_id: str = Depends(get_session_id),
):
    cart = await cart_crud.get_or_create_cart(db, user_id, session_id)
    is_valid, errors = await cart_crud.validate_cart(db, cart.id)
    return {"is_valid": is_valid, "errors": errors}


@router.post("/merge")
async def merge_carts(
    anonymous_session_id: str,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    user: Annotated[User, Depends(current_user)] = None,
):
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Необходима авторизация")
    return await cart_crud.merge_carts(db, anonymous_session_id, user.id)
