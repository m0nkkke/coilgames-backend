from api.dependencies.auth.backend import auth_backend
from api.dependencies.rate_limit import login_rate_limit
from core.auth.fastapi_users import fastapi_users
from core.config import settings
from fastapi import APIRouter, Depends
from schemas.user import UserCreate, UserRead

router = APIRouter(
    prefix=settings.api.v1.auth,
    tags=["auth"],
)

# /login
# /logout
router.include_router(
    router=fastapi_users.get_auth_router(auth_backend),
    dependencies=[Depends(login_rate_limit)],
)

# /register
router.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
)

# /request-verify-token
# /verify
router.include_router(
    router=fastapi_users.get_verify_router(UserRead),
)

# /forgot-password
# /reset-password
router.include_router(
    router=fastapi_users.get_reset_password_router(),
)
