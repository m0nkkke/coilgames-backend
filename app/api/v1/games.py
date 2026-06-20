import os
from typing import Annotated

import httpx
from api.dependencies.auth.user_role import require_moderator
from api.dependencies.cache import GameCacheDep
from core.config import settings
from core.exceptions import ConflictException, NotFoundException
from crud.games.game import game_crud
from crud.games.game_search import GameSearchCRUD
from db.db_helper import db_helper
from fastapi import APIRouter, Depends, HTTPException, Query, status
from schemas.games.game import (
    GameCreate,
    GameDetailResponse,
    GameListResponse,
    GameSearchFilters,
    GameSearchResponse,
    GameSearchResult,
    GameUpdate,
    GameWithCategoriesAndTagsResponse,
    PublisherListResponse,
    SimilarGamesResponse,
    SortField,
)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix=settings.api.v1.games, tags=["games"])

# Инициализация векторного поиска
EMBEDDING_SERVICE_URL = os.getenv("EMBEDDING_SERVICE_URL", "http://host.docker.internal:8001")
game_search_crud = GameSearchCRUD(EMBEDDING_SERVICE_URL)


@router.post("/", response_model=GameWithCategoriesAndTagsResponse, status_code=201, summary="Создать игру")
async def create_game(
    data: GameCreate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    cache: GameCacheDep,
):
    if data.sku:
        existing = await game_crud.get_by_sku(db, data.sku)
        if existing:
            raise ConflictException(f"Игра с SKU '{data.sku}' уже существует")

    game = await game_crud.create(db, data)
    await cache.invalidate_catalog()
    return game


@router.get("/", response_model=GameListResponse, summary="Получить список игр")
async def get_games(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    cache: GameCacheDep,
    # Пагинация
    page: int = Query(1, ge=1, description="Номер страницы"),
    page_size: int = Query(20, ge=1, le=100, description="Размер страницы"),
    # Сортировка
    sort: SortField | None = Query(None, description="Сортировка"),
    # Фильтры поиска
    search: str | None = Query(None, description="Поиск по названию"),
    category_ids: list[int] | None = Query(None, description="ID категорий"),
    tag_ids: list[int] | None = Query(None, description="ID тегов"),
    min_price: float | None = Query(None, ge=0, description="Минимальная цена"),
    max_price: float | None = Query(None, ge=0, description="Максимальная цена"),
    is_for_kids: bool | None = Query(None, description="Для детей"),
    is_available: bool | None = Query(None, description="В наличии"),
    is_on_sale: bool | None = Query(None, description="Со скидкой"),
    min_players: int | None = Query(None, ge=1, description="Минимум игроков"),
    max_players: int | None = Query(None, ge=1, description="Максимум игроков"),
    time_playing_min: list[int] | None = Query(None, description="Нижние границы диапазонов времени (мин)"),
    time_playing_max: list[int] | None = Query(None, description="Верхние границы диапазонов времени (мин)"),
    difficulty_level: int | None = Query(None, ge=1, le=5, description="Уровень сложности"),
    min_rating: float | None = Query(None, ge=0, le=5, description="Минимальный рейтинг"),
    publishers: list[str] | None = Query(None, description="Издатель"),
):
    """Получить список игр с фильтрами и пагинацией"""
    skip = (page - 1) * page_size

    filters = GameSearchFilters(
        sort=sort,
        search=search,
        category_ids=category_ids,
        tag_ids=tag_ids,
        min_price=min_price,
        max_price=max_price,
        is_for_kids=is_for_kids,
        is_available=is_available,
        is_on_sale=is_on_sale,
        min_players=min_players,
        max_players=max_players,
        time_playing_min=time_playing_min,
        time_playing_max=time_playing_max,
        difficulty_level=difficulty_level,
        min_rating=min_rating,
        publishers=publishers,
    )

    filters_dict = filters.model_dump(mode="json")

    # Проверка кэша
    cached = await cache.get_catalog(page, page_size, filters_dict)
    if cached:
        return GameListResponse(**cached)

    # БД
    skip = (page - 1) * page_size

    games, total = await game_crud.get_all(db, skip, page_size, filters)

    response = GameListResponse(
        games=games,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )

    await cache.set_catalog(page, page_size, filters_dict, response.model_dump(mode="json"))
    return response


@router.get("/featured", response_model=list[GameWithCategoriesAndTagsResponse], summary="Получить рекомендуемые игры")
async def get_featured_games(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    cache: GameCacheDep,
    limit: int = Query(10, ge=1, le=50),
):
    cached = await cache.get_featured()
    if cached:
        return cached

    games = await game_crud.get_featured_games(db, limit)
    serialized = [GameWithCategoriesAndTagsResponse.model_validate(g).model_dump(mode="json") for g in games]
    await cache.set_featured(serialized)
    return games


@router.get("/new", response_model=list[GameWithCategoriesAndTagsResponse], summary="Получить новые игры")
async def get_new_games(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    cache: GameCacheDep,
    limit: int = Query(20, ge=1, le=50),
):
    cached = await cache.get_new_games()
    if cached:
        return cached

    games = await game_crud.get_new_games(db, limit)
    serialized = [GameWithCategoriesAndTagsResponse.model_validate(g).model_dump(mode="json") for g in games]
    await cache.set_new_games(serialized)
    return games


@router.get("/search", response_model=GameListResponse, summary="Поиск игр")
async def search_games(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    q: str = Query(..., min_length=2, description="Поисковый запрос"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    """Полнотекстовый поиск игр"""
    games, total = await game_crud.search(db, q, skip, limit)

    return GameListResponse(games=games, total=total, page=skip // limit + 1, page_size=limit)


# ============================================================================
# ВЕКТОРНЫЙ ПОИСК
# ============================================================================


@router.get("/vector-search", response_model=GameSearchResponse, summary="Семантический поиск игр")
async def vector_search_games(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    query: str = Query(..., min_length=1, max_length=500, description="Поисковый запрос"),
    limit: int = Query(10, ge=1, le=50, description="Количество результатов"),
    min_similarity: float = Query(0.3, ge=0.0, le=1.0, description="Минимальная схожесть"),
    only_available: bool = Query(True, description="Только доступные игры"),
):
    """
    Семантический поиск игр по запросу

    Примеры запросов:
    - "кооперативная стратегия"
    - "игра для детей 7 лет"
    - "квест с загадками"
    - "быстрая карточная игра"

    Возвращает игры отсортированные по релевантности (similarity от 0 до 1)
    """
    try:
        results = await game_search_crud.search_games(
            db=db, query=query, limit=limit, min_similarity=min_similarity, only_available=only_available
        )

        return GameSearchResponse(query=query, results=[GameSearchResult(**game) for game in results], total=len(results))

    except httpx.HTTPError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"Сервис векторизации недоступен: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Ошибка при поиске: {str(e)}")


@router.get("/embedding-service/health", summary="Проверка сервиса векторизации")
async def check_embedding_service():
    """Проверка доступности сервиса векторизации (для мониторинга)"""
    is_healthy = await game_search_crud.health_check()

    if is_healthy:
        return {"status": "healthy", "service": "embedding-service", "url": EMBEDDING_SERVICE_URL}
    else:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Сервис векторизации недоступен")


@router.get("/publishers", response_model=PublisherListResponse, summary="Получить список издателей")
async def get_publishers(
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    cache: GameCacheDep,
):
    cached = await cache.get_publishers()
    if cached:
        return PublisherListResponse(**cached)

    publishers, total = await game_crud.get_publishers(db)
    response = PublisherListResponse(publishers=publishers, total=total)
    await cache.set_publishers(response.model_dump(mode="json"))
    return response


@router.get("/{game_id}", response_model=GameDetailResponse, summary="Получить игру")
async def get_game(
    game_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить детальную информацию об игре"""
    game = await game_crud.get(db, game_id, load_relations=True)
    if not game:
        raise NotFoundException(f"Игра с ID {game_id} не найдена")

    # Получаем изображения
    images = await game_crud.get_game_images(db, game_id)

    game_response = GameDetailResponse.model_validate(game)
    game_response.images = images
    return game_response


@router.get("/{game_id}/similar", response_model=SimilarGamesResponse, summary="Получить похожие игры")
async def get_similar_games(
    game_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    limit: int = Query(5, ge=1, le=20, description="Количество похожих игр"),
    only_available: bool = Query(True, description="Только доступные игры"),
):
    """
    Получить игры похожие на указанную

    Используется для блока "Вам также может понравиться" на странице товара
    """
    try:
        results = await game_search_crud.get_similar_games(db=db, game_id=game_id, limit=limit, only_available=only_available)

        if not results:
            return SimilarGamesResponse(game_id=game_id, similar_games=[], total=0)

        return SimilarGamesResponse(
            game_id=game_id, similar_games=[GameSearchResult(**game) for game in results], total=len(results)
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Ошибка при получении похожих игр: {str(e)}"
        )


@router.get("/slug/{slug}", response_model=GameDetailResponse, summary="Получить игру по slug")
async def get_game_by_slug(
    slug: str,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить игру по slug"""
    game = await game_crud.get_by_slug(db, slug, load_relations=True)
    if not game:
        raise NotFoundException(f"Игра со slug '{slug}' не найдена")

    # Получаем изображения
    images = await game_crud.get_game_images(db, game.id)

    game_response = GameDetailResponse.model_validate(game)
    game_response.images = images
    return game_response


@router.get("/sku/{sku}", response_model=GameWithCategoriesAndTagsResponse, summary="Получить игру по SKU")
async def get_game_by_sku(
    sku: str,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
):
    """Получить игру по SKU"""
    game = await game_crud.get_by_sku(db, sku)
    if not game:
        raise NotFoundException(f"Игра с SKU '{sku}' не найдена")
    return game


@router.put(
    "/{game_id}",
    response_model=GameWithCategoriesAndTagsResponse,
    dependencies=[Depends(require_moderator)],
    summary="Обновить игру",
)
async def update_game(
    game_id: int,
    data: GameUpdate,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    cache: GameCacheDep,
):
    if data.sku:
        existing = await game_crud.get_by_sku(db, data.sku)
        if existing and existing.id != game_id:
            raise ConflictException(f"Игра с SKU '{data.sku}' уже существует")

    await cache.invalidate_game(game_id)
    await cache.invalidate_catalog()

    return await game_crud.update(db, game_id, data)


@router.delete("/{game_id}", dependencies=[Depends(require_moderator)], status_code=204, summary="Удалить игру")
async def delete_game(
    game_id: int,
    db: Annotated[AsyncSession, Depends(db_helper.session_getter)],
    cache: GameCacheDep,
):
    await game_crud.delete(db, game_id)
