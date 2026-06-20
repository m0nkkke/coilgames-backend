import httpx
from core.config import settings


class EmbeddingServiceClient:
    """
    HTTP-клиент для внешнего сервиса векторизации текста.
    Сервис принимает текст и возвращает вектор размерностью 768.
    """

    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    async def vectorize(self, text: str) -> list[float]:
        """
        Векторизует текст через внешний сервис.

        Args:
            text: Исходный текст

        Returns:
            Список float — вектор размерностью 768

        Raises:
            httpx.HTTPStatusError: если сервис вернул ошибку
            httpx.TimeoutException: если сервис не ответил вовремя
        """
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.base_url}/vectorize",
                json={"text": text},
            )
            response.raise_for_status()
            data = response.json()
            return data["embedding"]

    async def health_check(self) -> bool:
        """Проверяет доступность сервиса."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/health")
                return response.status_code == 200
        except Exception:
            return False


# Синглтон — инициализируется из настроек
embedding_client = EmbeddingServiceClient(base_url=settings.ai.embedding_service_url)
