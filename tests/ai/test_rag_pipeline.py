"""
Unit tests for AI provider implementations.
httpx calls are intercepted with pytest-httpx; the genai SDK is monkeypatched.
"""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest


# ---------------------------------------------------------------------------
# OllamaProvider
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ollama_generate_message_structure(httpx_mock):
    """System prompt must be first (system role), user question must be last (user role)."""
    httpx_mock.add_response(
        method="POST",
        url="http://localhost:11434/api/chat",
        json={
            "message": {"content": "Рекомендую Каркассон"},
            "eval_count": 42,
        },
    )

    from ai.model_manager import OllamaProvider

    provider = OllamaProvider(base_url="http://localhost:11434", model="qwen2.5:7b")
    history = [
        {"role": "user", "parts": "Привет"},
        {"role": "model", "parts": "Привет! Чем могу помочь?"},
    ]
    result = await provider.generate(
        system_prompt="Ты консультант по играм. Каталог: ...",
        history=history,
        user_message="Посоветуй игру на двоих",
    )

    request = httpx_mock.get_request()
    messages = json.loads(request.content)["messages"]

    assert messages[0]["role"] == "system", "First message must be system role"
    assert messages[0]["content"] == "Ты консультант по играм. Каталог: ..."
    assert messages[-1]["role"] == "user", "Last message must be user role"
    assert messages[-1]["content"] == "Посоветуй игру на двоих"
    assert result.text == "Рекомендую Каркассон"
    assert result.tokens_used == 42
    assert result.model_name == "qwen2.5:7b"


@pytest.mark.asyncio
async def test_ollama_generate_history_role_conversion(httpx_mock):
    """Gemini 'model' role must be converted to 'assistant' for Ollama."""
    httpx_mock.add_response(
        method="POST",
        url="http://localhost:11434/api/chat",
        json={"message": {"content": "ОК"}, "eval_count": 5},
    )

    from ai.model_manager import OllamaProvider

    provider = OllamaProvider(base_url="http://localhost:11434", model="qwen2.5:7b")
    history = [{"role": "model", "parts": "Предыдущий ответ ассистента"}]
    await provider.generate(system_prompt="...", history=history, user_message="Вопрос")

    messages = json.loads(httpx_mock.get_request().content)["messages"]
    assistant_turn = messages[1]
    assert assistant_turn["role"] == "assistant"
    assert assistant_turn["content"] == "Предыдущий ответ ассистента"


@pytest.mark.asyncio
async def test_ollama_health_check_pass(httpx_mock):
    httpx_mock.add_response(
        method="GET",
        url="http://localhost:11434/api/tags",
        json={"models": [{"name": "qwen2.5:7b"}, {"name": "llama3:8b"}]},
    )

    from ai.model_manager import OllamaProvider

    provider = OllamaProvider(base_url="http://localhost:11434", model="qwen2.5:7b")
    assert await provider.health_check() is True


@pytest.mark.asyncio
async def test_ollama_health_check_model_missing(httpx_mock):
    httpx_mock.add_response(
        method="GET",
        url="http://localhost:11434/api/tags",
        json={"models": [{"name": "llama3:8b"}]},
    )

    from ai.model_manager import OllamaProvider

    provider = OllamaProvider(base_url="http://localhost:11434", model="qwen2.5:7b")
    assert await provider.health_check() is False


@pytest.mark.asyncio
async def test_ollama_health_check_service_down(httpx_mock):
    httpx_mock.add_exception(Exception("Connection refused"))

    from ai.model_manager import OllamaProvider

    provider = OllamaProvider(base_url="http://localhost:11434", model="qwen2.5:7b")
    assert await provider.health_check() is False


# ---------------------------------------------------------------------------
# GeminiProvider
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_gemini_generate_uses_system_instruction(monkeypatch):
    """GeminiProvider must pass system_prompt via system_instruction, not as the user message."""
    from google.genai import types

    captured = {}

    mock_response = MagicMock()
    mock_response.text = "Вот игры для вас"
    mock_response.usage_metadata.total_token_count = 100

    mock_chat = MagicMock()
    mock_chat.send_message = AsyncMock(return_value=mock_response)

    def fake_create(model, history, config):
        captured["config"] = config
        return mock_chat

    mock_chats = MagicMock()
    mock_chats.create = fake_create

    mock_aio = MagicMock()
    mock_aio.chats = mock_chats

    mock_client = MagicMock()
    mock_client.aio = mock_aio

    from ai.model_manager import GeminiProvider

    provider = GeminiProvider.__new__(GeminiProvider)
    provider._model_name = "gemini-2.0-flash"
    provider._client = mock_client

    result = await provider.generate(
        system_prompt="Инструкция с каталогом",
        history=[],
        user_message="Посоветуй игру",
    )

    assert isinstance(captured["config"], types.GenerateContentConfig)
    assert captured["config"].system_instruction == "Инструкция с каталогом"
    mock_chat.send_message.assert_called_once_with("Посоветуй игру")
    assert result.text == "Вот игры для вас"
    assert result.tokens_used == 100


# ---------------------------------------------------------------------------
# RAGPipeline — static-response paths (no DB / LLM needed)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_rag_recommend_returns_static_when_no_games():
    """When search returns empty list, pipeline returns the static no-games response."""
    from ai.rag_pipeline import RAGPipeline, STATIC_NO_GAMES

    pipeline = RAGPipeline.__new__(RAGPipeline)
    pipeline._search_crud = MagicMock()
    pipeline._search_crud.search_games = AsyncMock(return_value=[])

    result = await pipeline.answer(db=MagicMock(), user_message="Что-то", session_history=[])
    assert result is STATIC_NO_GAMES


@pytest.mark.asyncio
async def test_rag_recommend_returns_static_when_low_relevance():
    """When all similarities are below threshold, pipeline returns the irrelevant response."""
    from ai.rag_pipeline import RAGPipeline, STATIC_IRRELEVANT
    from core.config import settings

    pipeline = RAGPipeline.__new__(RAGPipeline)
    pipeline._search_crud = MagicMock()
    pipeline._search_crud.search_games = AsyncMock(
        return_value=[{"similarity": settings.ai.rag_relevance_threshold - 0.001, "title": "Game"}]
    )

    result = await pipeline.answer(db=MagicMock(), user_message="Что-то", session_history=[])
    assert result is STATIC_IRRELEVANT
