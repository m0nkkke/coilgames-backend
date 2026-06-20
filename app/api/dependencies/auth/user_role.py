from collections.abc import Callable

from core.auth.fastapi_users import current_user
from core.exceptions import ForbiddenException
from fastapi import Depends, HTTPException, status
from models.user import User, UserRole


def require_role(required_role: UserRole) -> Callable:
    async def role_checker(user: User = Depends(current_user)) -> User:  # noqa
        if not user:
            raise ForbiddenException("Не авторизован")

        if user.role == UserRole.ADMIN:
            return user

        if user.role != required_role:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Недостаточно прав")

        return user

    return role_checker


require_admin = require_role(UserRole.ADMIN)
require_moderator = require_role(UserRole.MODERATOR)
require_redactor = require_role(UserRole.REDACTOR)
