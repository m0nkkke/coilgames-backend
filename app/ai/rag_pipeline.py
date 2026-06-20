import logging
import re

from ai.embedding_service import embedding_client
from ai.model_manager import ModelResponse, model_provider
from ai.prompts import (
    FIRST_MOVE_SYSTEM_PROMPT,
    GAME_CONSULTANT_SYSTEM_PROMPT,
    RULES_SYSTEM_PROMPT,
    build_rules_context,
)
from core.config import settings
from crud.games.game_file_chunk import game_file_chunk_crud
from crud.games.game_search import GameSearchCRUD
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# Фиксированный запрос для сценария "первый ход"
FIRST_MOVE_QUERY = "подготовка к игре первый ход начало игры раздача компонентов"

# Статичные ответы — возвращаются без вызова модели

STATIC_NO_GAMES = ModelResponse(
    text=(
        "К сожалению, я не нашёл подходящих игр в каталоге по вашему запросу. "
        "Попробуйте описать иначе — например, укажите количество игроков, "
        "жанр или примерное время партии."
    ),
    model_name="static",
    tokens_used=0,
    latency_ms=0,
)

STATIC_IRRELEVANT = ModelResponse(
    text=(
        "Я консультант по настольным играм и могу помочь выбрать игру, "
        "объяснить правила или рассказать о первом ходе. "
        "Задайте вопрос по теме — например: «посоветуй игру на двоих» "
        "или «как начать играть в Каркассон»."
    ),
    model_name="static",
    tokens_used=0,
    latency_ms=0,
)

STATIC_NO_CHUNKS = ModelResponse(
    text=("Правила этой игры ещё не загружены в систему. Обратитесь к администратору или найдите правила на сайте издателя."),
    model_name="static",
    tokens_used=0,
    latency_ms=0,
)


class RAGPipeline:
    """
    Оркестратор трёх RAG-сценариев с защитными проверками:

    1. recommend   — подбор игры по описанию (поиск по каталогу)
    2. rules       — ответ на вопрос по правилам конкретной игры
    3. first_move  — объяснение подготовки и первого хода

    Защитные слои (до вызова модели):
    - Слой 1: проверка наличия данных (игры/чанки есть?)
    - Слой 2: проверка релевантности через max_similarity из семантического поиска
    """

    def __init__(self):
        self._search_crud = GameSearchCRUD(embedding_service_url=settings.ai.embedding_service_url)

    # Сценарий 1: рекомендация игр

    async def answer(
        self,
        db: AsyncSession,
        user_message: str,
        session_history: list[dict],
    ) -> ModelResponse:
        """Подбор игры по описанию — RAG по каталогу."""
        logger.info("RAG recommend: старт | запрос='%s'", user_message[:60])
        games = await self._search_crud.search_games(
            db=db,
            query=user_message,
            limit=settings.ai.rag_top_k,
            min_similarity=0.0,
            only_available=False,
        )

        # Слой 1: нет игр совсем
        if not games:
            logger.info("RAG recommend: игры не найдены для '%s'", user_message[:60])
            return STATIC_NO_GAMES

        # Слой 2: проверка релевантности по max similarity
        max_similarity = max(g.get("similarity", 0) for g in games)
        if max_similarity < settings.ai.rag_relevance_threshold:
            logger.info(
                "RAG recommend: низкая релевантность %.3f < %.3f для '%s'",
                max_similarity,
                settings.ai.rag_relevance_threshold,
                user_message[:60],
            )
            return STATIC_IRRELEVANT

        logger.info(
            "RAG recommend: %d игр, max_similarity=%.3f для '%s'",
            len(games),
            max_similarity,
            user_message[:60],
        )

        context = self._build_catalog_context(games)
        system_prompt = GAME_CONSULTANT_SYSTEM_PROMPT.format(context=context)

        response = await model_provider.generate(
            system_prompt=system_prompt,
            history=self._build_history(session_history),
            user_message=user_message,
        )

        logger.info(
            "RAG recommend: завершён | провайдер=%s | токены=%d | задержка=%dms",
            response.model_name,
            response.tokens_used,
            response.latency_ms,
        )
        return response

    # Сценарий 2: вопрос по правилам

    async def answer_rules(
        self,
        db: AsyncSession,
        game_id: int,
        game_title: str,
        user_message: str,
        session_history: list[dict],
    ) -> ModelResponse:
        """Ответ на вопрос по правилам конкретной игры — RAG по чанкам."""
        logger.info(
            "RAG rules: старт | game_id=%d | запрос='%s'",
            game_id,
            user_message[:60],
        )
        try:
            query_vector = await embedding_client.vectorize(user_message)
        except Exception as e:
            logger.warning("RAG rules: embedding-сервис недоступен | game_id=%d | %s", game_id, e)
            return ModelResponse(
                text="Сервис временно недоступен. Попробуйте позже.",
                model_name="static",
                tokens_used=0,
                latency_ms=0,
            )

        chunks = await game_file_chunk_crud.search_by_game(
            db=db,
            game_id=game_id,
            query_vector=query_vector,
            limit=settings.ai.rag_top_k,
            min_similarity=settings.ai.rag_min_similarity,
        )

        # Слой 1: нет чанков для этой игры
        if not chunks:
            logger.info("RAG rules: нет чанков для игры %d", game_id)
            return STATIC_NO_CHUNKS

        logger.info(
            "RAG rules: %d чанков для игры %d, запрос '%s'",
            len(chunks),
            game_id,
            user_message[:60],
        )

        context = build_rules_context(chunks)
        system_prompt = RULES_SYSTEM_PROMPT.format(game_title=game_title, context=context)

        response = await model_provider.generate(
            system_prompt=system_prompt,
            history=self._build_history(session_history),
            user_message=user_message,
        )

        logger.info(
            "RAG rules: завершён | game_id=%d | провайдер=%s | токены=%d | задержка=%dms",
            game_id,
            response.model_name,
            response.tokens_used,
            response.latency_ms,
        )
        return response

    # Сценарий 3: первый ход

    async def answer_first_move(
        self,
        db: AsyncSession,
        game_id: int,
        game_title: str,
        session_history: list[dict],
    ) -> ModelResponse:
        """Объяснение подготовки и первого хода."""
        logger.info("RAG first_move: старт | game_id=%d | игра='%s'", game_id, game_title)
        try:
            query_vector = await embedding_client.vectorize(FIRST_MOVE_QUERY)
        except Exception as e:
            logger.warning("RAG first_move: embedding-сервис недоступен | game_id=%d | %s", game_id, e)
            return ModelResponse(
                text="Сервис временно недоступен. Попробуйте позже.",
                model_name="static",
                tokens_used=0,
                latency_ms=0,
            )

        chunks = await game_file_chunk_crud.search_by_game(
            db=db,
            game_id=game_id,
            query_vector=query_vector,
            limit=settings.ai.rag_top_k,
            min_similarity=settings.ai.rag_min_similarity,
        )

        # Слой 1: нет чанков для этой игры
        if not chunks:
            logger.info("RAG first_move: нет чанков для игры %d", game_id)
            return STATIC_NO_CHUNKS

        logger.info("RAG first_move: %d чанков для игры %d", len(chunks), game_id)

        context = build_rules_context(chunks)
        system_prompt = FIRST_MOVE_SYSTEM_PROMPT.format(
            game_title=game_title,
            context=context,
        )

        user_message = f"Объясни как начать играть в «{game_title}»"

        response = await model_provider.generate(
            system_prompt=system_prompt,
            history=self._build_history(session_history),
            user_message=user_message,
        )

        logger.info(
            "RAG first_move: завершён | game_id=%d | провайдер=%s | токены=%d | задержка=%dms",
            game_id,
            response.model_name,
            response.tokens_used,
            response.latency_ms,
        )
        return response

    # Вспомогательные методы

    def _build_history(self, session_history: list[dict]) -> list[dict]:
        provider = getattr(settings.ai, "provider", None)

        if provider != "ollama":
            return []

        return session_history

    def _build_catalog_context(self, games: list[dict]) -> str:
        """Формирует контекст из списка игр каталога."""
        if not games:
            return "Подходящих игр в каталоге не найдено."

        lines = []
        for i, game in enumerate(games, start=1):
            price_info = self._format_price(game)
            availability = "В наличии" if game.get("is_available") else "Нет в наличии"
            description = self._clean_description(game.get("full_description"))
            lines.append(f"{i}. **{game['title']}** (slug: {game['slug']}) — {availability}\n   {price_info}\n   {description}")
        return "\n\n".join(lines)

    @staticmethod
    def _clean_description(text: str | None, max_len: int = 400) -> str:
        if not text:
            return "Описание отсутствует."
        clean = re.sub(r"<[^>]+>", " ", text)
        clean = re.sub(r"\s+", " ", clean).strip()
        if len(clean) > max_len:
            clean = clean[:max_len].rsplit(" ", 1)[0] + "…"
        return clean

    @staticmethod
    def _format_price(game: dict) -> str:
        if game.get("is_on_sale") and game.get("sale_price") is not None:
            return f"Цена: ~~{game['base_price']} ₽~~ → **{game['sale_price']} ₽** (скидка)"
        if game.get("base_price") is not None:
            return f"Цена: {game['base_price']} ₽"
        return "Цена: уточняйте"


# Синглтон
rag_pipeline = RAGPipeline()


# Конвертация истории сообщений из БД → формат Gemini


def convert_messages_to_history(messages: list) -> list[dict]:
    """
    Конвертирует Message-объекты из БД в формат истории для провайдеров.
    Последнее сообщение исключается — оно передаётся в generate() как user_message.
    Формат: [{"role": "user"|"model", "parts": "..."}]
    """
    role_map = {"user": "user", "assistant": "model"}
    relevant = messages[:-1] if messages else []
    return [{"role": role_map.get(msg.role, "user"), "parts": msg.content} for msg in relevant]
