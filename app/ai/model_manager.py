import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx
from core.config import settings
from gigachat import GigaChat
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)


# Структура результата


@dataclass
class ModelResponse:
    text: str
    model_name: str
    tokens_used: int | None
    latency_ms: int


# Базовый класс


class BaseModelProvider(ABC):
    """Общий интерфейс для всех LLM-провайдеров."""

    @abstractmethod
    async def generate(
        self,
        system_prompt: str,
        history: list[dict],  # [{"role": "user"|"model", "parts": "..."}]
        user_message: str,
    ) -> ModelResponse: ...

    @property
    @abstractmethod
    def model_name(self) -> str: ...

    async def health_check(self) -> bool:
        return True


# Gemini


class GeminiProvider(BaseModelProvider):
    """
    Провайдер Google Gemini через новый SDK google-genai.
    Поддерживает multi-turn историю в рамках сессии.
    """

    def __init__(self, api_key: str, model: str = "gemini-2.0-flash", proxy: str = ""):
        self._model_name = model
        self._client = self._build_client(api_key, proxy or None)

    @staticmethod
    def _build_client(api_key: str, proxy: str | None) -> genai.Client:
        """
        Создаёт genai.Client с опциональным прокси.

        HttpOptions.httpx_async_client позволяет передать готовый httpx.AsyncClient
        с прокси напрямую в SDK — прокси применяется только для запросов к Gemini API,
        остальные сервисы (MinIO, БД, embedding) не затрагиваются.
        """
        if not proxy:
            return genai.Client(api_key=api_key)

        safe = proxy.split("@")[-1] if "@" in proxy else proxy
        logger.info("Gemini: используется прокси %s", safe)

        proxied_client = httpx.AsyncClient(proxy=proxy)
        http_options = types.HttpOptions(httpx_async_client=proxied_client)
        return genai.Client(api_key=api_key, http_options=http_options)

    @property
    def model_name(self) -> str:
        return self._model_name

    async def generate(
        self,
        system_prompt: str,
        history: list[dict],
        user_message: str,
    ) -> ModelResponse:
        """
        Args:
            system_prompt: Инструкции + RAG-контекст; передаётся как system_instruction.
            history: Предыдущие turns сессии (без текущего сообщения).
                     Формат: [{"role": "user"|"model", "parts": "текст"}, ...]
            user_message: Текущий вопрос пользователя; отправляется как обычное сообщение.
        """
        start = time.time()

        gemini_history = [
            types.Content(
                role=turn["role"],
                parts=[types.Part(text=turn["parts"])],
            )
            for turn in history
        ]

        chat = self._client.aio.chats.create(
            model=self._model_name,
            history=gemini_history,
            config=types.GenerateContentConfig(system_instruction=system_prompt),
        )
        response = await chat.send_message(user_message)

        latency_ms = int((time.time() - start) * 1000)

        tokens_used = None
        if response.usage_metadata:
            tokens_used = response.usage_metadata.total_token_count

        return ModelResponse(
            text=response.text,
            model_name=self._model_name,
            tokens_used=tokens_used,
            latency_ms=latency_ms,
        )


# Gigachat


class GigachatProvider(BaseModelProvider):
    """
    Production-ready GigaChat provider (SDK version).
    """

    def __init__(self, auth_key: str, model: str = "GigaChat"):
        self._auth_key = auth_key
        self._model_name = model

        self._client: GigaChat | None = None

    @property
    def model_name(self) -> str:
        return self._model_name

    def _get_client(self) -> GigaChat:
        if self._client is None:
            self._client = GigaChat(
                credentials=self._auth_key,
                scope="GIGACHAT_API_PERS",
                model=self._model_name,
                verify_ssl_certs=False,  # ⚠️ для dev, потом убрать
            )
        return self._client

    def _build_messages(self, system_prompt, history, user_message):
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        for turn in history:
            role = "assistant" if turn["role"] == "model" else "user"
            messages.append({"role": role, "content": turn["parts"]})

        messages.append({"role": "user", "content": user_message})

        return messages

    async def generate(
        self,
        system_prompt: str,
        history: list[dict],
        user_message: str,
    ) -> ModelResponse:
        start = time.time()

        client = self._get_client()
        messages = self._build_messages(system_prompt, history, user_message)

        try:
            response = client.chat(
                {
                    "messages": messages,
                    "temperature": 0.7,
                    "repetition_penalty": 1,
                }
            )

            latency_ms = int((time.time() - start) * 1000)

            tokens_used = None
            if hasattr(response, "usage") and response.usage:
                tokens_used = getattr(response.usage, "total_tokens", None)

            return ModelResponse(
                text=response.choices[0].message.content,
                model_name=self._model_name,
                tokens_used=tokens_used,
                latency_ms=latency_ms,
            )

        except Exception:
            logger.exception("GigaChat generate failed")
            raise

    async def health_check(self) -> bool:
        try:
            client = self._get_client()
            models = client.get_models()
            return bool(models and getattr(models, "data", None))
        except Exception as e:
            logger.error("GigaChat health check failed: %s", e)
            return False


class OllamaProvider(BaseModelProvider):
    """
    Провайдер для локальной LLM через Ollama (OpenAI-совместимый HTTP API).

    Ollama запускается отдельным процессом или Docker-контейнером.
    Настройка через .env (см. docs/ollama.md):
        APP_PREFIX__AI__PROVIDER=local
        APP_PREFIX__AI__OLLAMA_BASE_URL=http://localhost:11434
        APP_PREFIX__AI__OLLAMA_MODEL=qwen2.5:7b

    Рекомендуемые модели:
        qwen2.5:7b  — оптимален для русского языка, 8 GB VRAM (RTX 3060 Ti / 4060)
        qwen2.5:3b  — для 4 GB VRAM (RTX 3050 / 4050)
    """

    def __init__(self, base_url: str, model: str = "qwen2.5:7b"):
        self._base_url = base_url.rstrip("/")
        self._model_name = model
        logger.info("OllamaProvider: url=%s model=%s", self._base_url, self._model_name)

    @property
    def model_name(self) -> str:
        return self._model_name

    async def generate(
        self,
        system_prompt: str,
        history: list[dict],
        user_message: str,
    ) -> ModelResponse:
        """
        Отправляет запрос в Ollama через /api/chat.
        Структура сообщений: system (контекст/инструкции) → история → user (текущий вопрос).
        """
        start = time.time()

        messages = [{"role": "system", "content": system_prompt}]
        for turn in history:
            role = "assistant" if turn["role"] == "model" else turn["role"]
            messages.append({"role": role, "content": turn["parts"]})
        messages.append({"role": "user", "content": user_message})

        payload = {
            "model": self._model_name,
            "messages": messages,
            "stream": False,
            "think": False,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self._base_url}/api/chat",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

        latency_ms = int((time.time() - start) * 1000)

        return ModelResponse(
            text=data["message"]["content"],
            model_name=self._model_name,
            tokens_used=data.get("eval_count"),
            latency_ms=latency_ms,
        )

    async def health_check(self) -> bool:
        """Проверяет что Ollama запущена и нужная модель доступна."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self._base_url}/api/tags")
                if response.status_code != 200:
                    return False
                models = [m["name"] for m in response.json().get("models", [])]
                if self._model_name not in models:
                    logger.warning(
                        "Ollama: модель '%s' не найдена. Доступны: %s",
                        self._model_name,
                        models,
                    )
                    return False
                return True
        except Exception as exc:
            logger.error("Ollama health check failed: %s", exc)
            return False


# Фабрика


def create_model_provider() -> BaseModelProvider:
    """
    Создаёт нужного провайдера на основе settings.ai.provider.

    Значения AI_PROVIDER в .env:
        gemini  — Google Gemini (default)
        local   — локальная модель (не реализована)
    """
    provider = settings.ai.provider.lower()

    if provider == "gemini":
        if not settings.ai.gemini_api_key:
            raise ValueError("GEMINI_API_KEY не задан в .env. Добавьте его или смените AI_PROVIDER.")
        return GeminiProvider(
            api_key=settings.ai.gemini_api_key,
            model=settings.ai.gemini_model,
            proxy=settings.ai.proxy,
        )

    if provider == "gigachat":
        if not settings.ai.gigachat_auth_key:
            raise ValueError("GIGACHAT_AUTH_KEY не задан")

        return GigachatProvider(
            auth_key=settings.ai.gigachat_auth_key,
            model=settings.ai.gigachat_model,
        )

    if provider == "local":
        if not settings.ai.ollama_base_url:
            raise ValueError(
                "OLLAMA_BASE_URL не задан в .env. Добавьте APP_PREFIX__AI__OLLAMA_BASE_URL=http://host.docker.internal:11434"
            )
        return OllamaProvider(
            base_url=settings.ai.ollama_base_url,
            model=settings.ai.ollama_model,
        )

    raise ValueError(f"Неизвестный AI_PROVIDER='{provider}'. Допустимые значения: gemini, local")


# Синглтон провайдера
model_provider: BaseModelProvider = create_model_provider()
