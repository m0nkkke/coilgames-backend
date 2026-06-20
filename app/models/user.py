from datetime import date, datetime
from enum import Enum as PyEnum
from typing import TYPE_CHECKING

from db.base import Base
from fastapi_users.db import SQLAlchemyBaseUserTable, SQLAlchemyUserDatabase
from models.associations import user_favorite_games
from sqlalchemy import (
    JSON,
    TIMESTAMP,
    Boolean,
    Date,
    Integer,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .mixins.id_int_pk import IdIntPkMixin
from .types import UserIdType

if TYPE_CHECKING:
    from models.game import Game
    from sqlalchemy.ext.asyncio import AsyncSession


class UserRole(str, PyEnum):
    USER = "user"
    ADMIN = "admin"
    MODERATOR = "moderator"
    REDACTOR = "redactor"


class User(Base, IdIntPkMixin, SQLAlchemyBaseUserTable[UserIdType]):
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    birthday_date: Mapped[date] = mapped_column(Date, nullable=False)
    gender: Mapped[str] = mapped_column(String(25), nullable=False)
    is_email_newsletter: Mapped[bool] = mapped_column(Boolean, default=False)
    level: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
    )
    level_experience: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
    )
    image: Mapped[str | None] = mapped_column(String(1000))
    role: Mapped[str] = mapped_column(String(50), default=UserRole.USER)
    meta_data: Mapped[dict] = mapped_column(JSON, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))
    discount_used_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=True,
        default=None,
    )

    @classmethod
    def get_db(cls, session: "AsyncSession"):
        return SQLAlchemyUserDatabase(session, cls)

    def __str__(self):
        return self.display_name

    favorites: Mapped[list["Game"]] = relationship(
        "Game",
        secondary=user_favorite_games,
        lazy="selectin",
    )
