from typing import Annotated

from core.auth.user_manager import UserManager
from fastapi import Depends
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase

from .users import get_users_db

# TODO:
# if TYPE_CHECKING:
#     from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase


async def get_user_manager(users_db: Annotated[SQLAlchemyUserDatabase, Depends(get_users_db)]):
    yield UserManager(users_db)
