"""Ассоциативные таблицы для связей многие-ко-многим"""

from db.base import Base
from sqlalchemy import Column, ForeignKey, Integer, Table

# Связь Game <-> Category
game_categories = Table(
    "game_categories",
    Base.metadata,
    Column("game_id", Integer, ForeignKey("games.id", ondelete="CASCADE"), primary_key=True),
    Column("category_id", Integer, ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True),
)


# Связь Game <-> Tag
game_tags = Table(
    "game_tags",
    Base.metadata,
    Column("game_id", Integer, ForeignKey("games.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", Integer, ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)

# Связь User <-> Game (Избранное)
user_favorite_games = Table(
    "user_favorite_games",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("game_id", Integer, ForeignKey("games.id", ondelete="CASCADE"), primary_key=True),
)
