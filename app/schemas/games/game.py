from datetime import datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator
from schemas.games.category import CategoryResponse
from schemas.games.game_file import GameFileResponse
from schemas.games.game_question import GameQuestionResponse
from schemas.games.game_review import GameReviewResponse
from schemas.games.game_stock import GameStockBase, GameStockWithStoreResponse
from schemas.games.game_video import GameVideoResponse
from schemas.games.tag import TagResponse
from schemas.image import ImageResponse


class SortField(str, Enum):
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    RATING_ASC = "rating_asc"
    RATING_DESC = "rating_desc"
    REVIEWS_ASC = "reviews_asc"
    REVIEWS_DESC = "reviews_desc"
    NEWEST = "newest"
    OLDEST = "oldest"


# Base schemas
class GameBase(BaseModel):
    """Базовая схема игры"""

    sku: str | None = Field(None, max_length=64, description="Артикул")
    title: str = Field(..., min_length=1, max_length=512, description="Название игры")
    short_description: str | None = Field(None, max_length=1000, description="Краткое описание")
    full_description: str | None = Field(None, description="Полное описание")

    base_price: Decimal | None = Field(None, ge=0, description="Базовая цена")
    is_on_sale: bool | None = Field(False, description="Есть ли скидка")
    sale_price: Decimal | None = Field(None, ge=0, description="Цена со скидкой")
    # stock_quantity: int = Field(default=0, ge=0, description="Количество на складе")
    is_available: bool = Field(default=True, description="Доступность")

    publisher: str | None = Field(None, max_length=150, description="Издатель")
    isbn: str | None = Field(None, max_length=20, description="ISBN")

    min_players: int | None = Field(None, ge=1, description="Минимум игроков")
    max_players: int | None = Field(None, ge=1, description="Максимум игроков")
    average_time_playing: int | None = Field(None, gt=0, description="Среднее время игры (минуты)")
    is_for_kids: bool = Field(default=False, description="Для детей")
    difficulty_level: int | None = Field(None, ge=1, le=5, description="Сложность 1-5")

    game_metadata: dict = Field(default_factory=dict, description="Дополнительные метаданные")


# Create schemas
class GameCreate(GameBase):
    """Схема создания игры"""

    category_ids: list[int] = Field(default_factory=list, description="ID категорий")
    tag_ids: list[int] = Field(default_factory=list, description="ID тегов")

    # Остатки по магазинам
    stocks: list[GameStockBase] = Field(default_factory=list, description="Остатки по магазинам")
    # Пример: [{"store_id": 1, "quantity": 50}, {"store_id": 2, "quantity": 30}]


class GameUpdate(BaseModel):
    """Схема обновления игры"""

    sku: str | None = Field(None, max_length=64)
    title: str | None = Field(None, min_length=1, max_length=512)
    slug: str | None = Field(None, max_length=512)
    short_description: str | None = Field(None, max_length=1000)
    full_description: str | None = None

    base_price: Decimal | None = Field(None, ge=0)
    is_on_sale: bool | None = None
    sale_price: Decimal | None = Field(None, ge=0)
    is_available: bool | None = None

    publisher: str | None = Field(None, max_length=150)
    isbn: str | None = Field(None, max_length=20)

    min_players: int | None = Field(None, ge=1)
    max_players: int | None = Field(None, ge=1)
    average_time_playing: int | None = Field(None, gt=0)
    is_for_kids: bool | None = None
    difficulty_level: int | None = Field(None, ge=1, le=5)

    game_metadata: dict | None = None

    category_ids: list[int] | None = None
    tag_ids: list[int] | None = None


# Response schemas
class GameResponse(GameBase):
    """Базовая схема ответа игры"""

    id: int
    slug: str | None
    average_rating: Decimal
    review_count: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GameWithCategoriesAndTagsResponse(GameResponse):
    """Схема игры с категориями и тегами"""

    categories: list[CategoryResponse] = []
    tags: list[TagResponse] = []

    model_config = ConfigDict(from_attributes=True)


class GameDetailResponse(GameWithCategoriesAndTagsResponse):
    """Детальная схема игры со всеми связями"""

    images: list[ImageResponse] = []
    videos: list[GameVideoResponse] = []
    files: list[GameFileResponse] = []
    stocks: list[GameStockWithStoreResponse] = []  # Остатки по магазинам
    total_stock: int = 0  # Общее количество
    total_available: int = 0  # Доступно к заказу

    model_config = ConfigDict(from_attributes=True)


class GameWithReviewsResponse(GameDetailResponse):
    """Схема игры с отзывами"""

    reviews: list[GameReviewResponse] = []

    model_config = ConfigDict(from_attributes=True)


class GameWithQuestionsResponse(GameDetailResponse):
    """Схема игры с вопросами"""

    questions: list[GameQuestionResponse] = []

    model_config = ConfigDict(from_attributes=True)


class GameListResponse(BaseModel):
    """Схема списка игр"""

    games: list[GameWithCategoriesAndTagsResponse]
    total: int
    page: int = 1
    page_size: int = 20


class GameSearchFilters(BaseModel):
    """Фильтры для поиска игр"""

    sort: SortField | None = Field(None, description="Сортировка")
    search: str | None = Field(None, description="Поиск по названию")
    category_ids: list[int] | None = Field(None, description="Фильтр по категориям")
    tag_ids: list[int] | None = Field(None, description="Фильтр по тегам")
    min_price: Decimal | None = Field(None, ge=0, description="Минимальная цена")
    max_price: Decimal | None = Field(None, ge=0, description="Максимальная цена")
    is_for_kids: bool | None = Field(None, description="Для детей")
    is_available: bool | None = Field(None, description="В наличии")
    is_on_sale: bool | None = Field(None, description="Со скидкой")
    min_players: int | None = Field(None, ge=1, description="Минимум игроков")
    max_players: int | None = Field(None, ge=1, description="Максимум игроков")
    time_playing_min: list[int] | None = Field(None, description="Список нижних границ диапазонов (мин.)")
    time_playing_max: list[int] | None = Field(None, description="Список верхних границ диапазонов (мин.)")
    difficulty_level: int | None = Field(None, ge=1, le=5, description="Уровень сложности")
    min_rating: Decimal | None = Field(None, ge=0, le=5, description="Минимальный рейтинг")
    publishers: list[str] | None = Field(None, description="Издатель")

    @model_validator(mode="after")
    def validate_time_ranges(self) -> "GameSearchFilters":
        mins = self.time_playing_min
        maxs = self.time_playing_max

        if mins is None and maxs is None:
            return self

        if (mins is None) != (maxs is None):
            raise ValueError("time_playing_min и time_playing_max должны передаваться вместе")

        if len(mins) != len(maxs):
            raise ValueError("Количество элементов в time_playing_min и time_playing_max должно совпадать")

        for i, (mn, mx) in enumerate(zip(mins, maxs)):
            if mn < 1:
                raise ValueError(f"time_playing_min[{i}] должен быть >= 1")
            if mx < 1:
                raise ValueError(f"time_playing_max[{i}] должен быть >= 1")
            if mn > mx:
                raise ValueError(f"Диапазон {i}: min ({mn}) не может быть больше max ({mx})")

        return self


class GameSearchResult(BaseModel):
    """Результат векторного поиска одной игры"""

    id: int
    title: str
    slug: str | None = None
    full_description: str | None = None
    base_price: Decimal | None = None
    is_on_sale: bool = False
    sale_price: Decimal | None = None
    similarity: float = Field(..., ge=0.0, le=1.0, description="Схожесть с запросом (0-1)")

    model_config = ConfigDict(from_attributes=True)


class GameSearchResponse(BaseModel):
    """Ответ на векторный поиск игр"""

    query: str
    results: list[GameSearchResult]
    total: int


class SimilarGamesResponse(BaseModel):
    """Ответ для похожих игр"""

    game_id: int
    similar_games: list[GameSearchResult]
    total: int


class PublisherListResponse(BaseModel):
    publishers: list[str]
    total: int
