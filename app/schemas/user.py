from datetime import date, datetime

from fastapi_users import schemas
from models.types import UserIdType
from models.user import UserRole

from .enums.genders import GenderEnum


class UserRead(schemas.BaseUser[UserIdType]):
    display_name: str
    birthday_date: date
    gender: GenderEnum
    role: str
    is_email_newsletter: bool
    level: int
    level_experience: int
    image: str | None
    meta_data: dict
    created_at: datetime
    updated_at: datetime


class UserCreate(schemas.BaseUserCreate):
    display_name: str
    birthday_date: date
    gender: GenderEnum
    is_email_newsletter: bool | None = False
    role: UserRole = UserRole.USER
    meta_data: dict = {}


class UserUpdate(schemas.BaseUserUpdate):
    display_name: str | None
    birthday_date: date | None
    gender: str | None
    image: str | None
    is_email_newsletter: bool | None
    meta_data: dict | None
