from core.auth.user_manager import UserManager
from db.db_helper import db_helper
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from models.user import User, UserRole
from sqladmin.authentication import AuthenticationBackend
from sqlalchemy import select
from starlette.requests import Request


async def _get_user_manager(session) -> UserManager:
    users_db = SQLAlchemyUserDatabase(session, User)
    return UserManager(users_db)


ALLOWED_ROLES = {UserRole.ADMIN, UserRole.MODERATOR, UserRole.REDACTOR}


class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        email = str(form.get("username", ""))
        password = str(form.get("password", ""))

        if not email or not password:
            return False

        async with db_helper.session_factory() as session:
            user_manager = await _get_user_manager(session)
            try:
                user = await user_manager.get_by_email(email)
            except Exception:
                return False

            if not user or not user.is_active:
                return False

            verified, _ = user_manager.password_helper.verify_and_update(password, user.hashed_password)
            if not verified:
                return False

            if not user.is_superuser and user.role not in ALLOWED_ROLES:
                return False

            request.session["admin_id"] = str(user.id)
            request.session["admin_role"] = user.role
            return True

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        admin_id = request.session.get("admin_id")
        admin_role = request.session.get("admin_role")
        if not admin_id:
            return False

        async with db_helper.session_factory() as session:
            result = await session.execute(select(User).where(User.id == int(admin_id)))
            user = result.scalar_one_or_none()

        if not user or not user.is_active:
            return False

        if not user.is_superuser and user.role not in ALLOWED_ROLES:
            return False

        return True
