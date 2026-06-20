# dependencies/cart_session.py
from typing import Annotated
from uuid import uuid4

from core.auth.fastapi_users import current_optional_user
from fastapi import Depends, Header, Request
from models.user import User


async def get_user_or_session(
    request: Request,
    user: Annotated[User | None, Depends(current_optional_user)] = None,
    x_session_id: Annotated[str | None, Header()] = None,
) -> tuple[int | None, str | None]:
    """
    Получить user_id (если авторизован) или session_id (если анонимный)

    Returns:
        (user_id, session_id)
        - Если авторизован: (42, None)
        - Если анонимный: (None, "uuid-string")
    """
    if user:
        # Авторизованный пользователь - игнорируем session_id
        return user.id, None

    # Анонимный пользователь
    session_id = x_session_id or str(uuid4())
    return None, session_id


async def get_current_user_id(
    user: Annotated[User | None, Depends(current_optional_user)] = None,
) -> int | None:
    """Получить ID текущего пользователя (None если не авторизован)"""
    return user.id if user else None


async def get_session_id(
    x_session_id: Annotated[str | None, Header()] = None,
) -> str | None:
    """
    Получить session_id анонимного пользователя из заголовка.
    Генерация UUID — на клиенте
    """
    return x_session_id
