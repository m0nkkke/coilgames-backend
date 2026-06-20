import logging
from typing import TYPE_CHECKING

from core.config import settings
from fastapi import Request
from fastapi_users import BaseUserManager, IntegerIDMixin
from models.types import UserIdType
from models.user import User

if TYPE_CHECKING:
    from fastapi import Request

log = logging.getLogger(__name__)


class UserManager(IntegerIDMixin, BaseUserManager[User, UserIdType]):
    reset_password_token_secret = settings.access_token.reset_password_token_secret
    verification_token_secret = settings.access_token.verification_token_secret

    async def on_after_login(
        self,
        user: User,
        request: Request | None = None,
        response=None,
    ):
        log.warning("User %r has logged in.", user.id)

        if request is None:
            return

        session_id = request.headers.get("x-session-id")
        if not session_id:
            return

        try:
            from crud.cart import cart_crud
            from db.db_helper import db_helper

            async with db_helper.session_factory() as db:
                cart = await cart_crud.merge_carts(
                    db,
                    anonymous_session_id=session_id,
                    user_id=user.id,
                )
                log.info(
                    "Cart merged on login for user %r: %d items from session %r",
                    user.id,
                    len(cart.items),
                    session_id,
                )
        except Exception:
            log.exception("Failed to merge cart on login for user %r", user.id)

    async def on_after_register(self, user: User, request: Request | None = None):
        log.warning("User %r has registered.", user.id)

    async def on_after_forgot_password(self, user: User, token: str, request: Request | None = None):
        log.warning("User %r has forgot their password. Reset token: %r", user.id, token)

    async def on_after_request_verify(self, user: User, token: str, request: Request | None = None):
        log.warning("Verification requested for user %r. Verification token: %r", user.id, token)
