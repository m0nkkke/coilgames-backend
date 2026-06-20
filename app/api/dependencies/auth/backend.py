from core.auth.transport import cookie_transport
from fastapi_users.authentication import AuthenticationBackend

from .strategy import get_redis_strategy

auth_backend = AuthenticationBackend(
    name="access-tokens-db",
    transport=cookie_transport,
    get_strategy=get_redis_strategy,
)
