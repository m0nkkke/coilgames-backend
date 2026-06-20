from pydantic import BaseModel, Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class RunConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000


class DatabaseConfig(BaseModel):
    url: PostgresDsn
    echo: bool = False
    echo_pool: bool = False
    pool_size: int = 10
    max_overflow: int = 10

    naming_convention: dict[str, str] = {
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }


class AccessToken(BaseModel):
    lifetime_seconds: int = 3600
    reset_password_token_secret: str
    verification_token_secret: str


class ApiV1Prefix(BaseModel):
    prefix: str = "/v1"
    auth: str = "/auth"
    users: str = "/users"
    chat: str = "/chat"
    games: str = "/games"
    images: str = "/images"
    stores: str = "/stores"
    carts: str = "/carts"
    orders: str = "/orders"
    favorites: str = "/favorites"


class ApiPrefix(BaseModel):
    prefix: str = "/api"
    v1: ApiV1Prefix = ApiV1Prefix()


class S3Settings(BaseModel):
    """Настройки S3/MinIO хранилища"""

    endpoint: str = Field(default="http://minio:9000", description="URL MinIO сервера")
    public_endpoint: str = Field(default="http://localhost:9000", description="Публичный endpoint")
    access_key: str = Field(default="minioadmin", description="Access key для аутентификации")
    secret_key: str = Field(default="minioadmin", description="Secret key для аутентификации")
    bucket_name: str = Field(default="cigshop-files", description="Имя bucket для хранения файлов")
    region: str = Field(default="us-east-1", description="Регион (для MinIO можно оставить любой)")


class AdminConfig(BaseModel):
    secret_key: str


class AIConfig(BaseModel):
    """
    Настройки AI-консультанта.

    В .env задаются через вложенный разделитель '__':
        APP_PREFIX__AI__PROVIDER=gemini
        APP_PREFIX__AI__GEMINI_API_KEY=your_key_here
        APP_PREFIX__AI__GEMINI_MODEL=gemini-2.0-flash
        APP_PREFIX__AI__EMBEDDING_SERVICE_URL=http://host.docker.internal:8001
        APP_PREFIX__AI__RAG_TOP_K=10
        APP_PREFIX__AI__RAG_MIN_SIMILARITY=0.3
    """

    # Провайдер модели: "gigachat | gemini" | "local"
    provider: str = "gigachat"

    # Sber Gigachat
    gigachat_auth_key: str = ""
    gigachat_model: str = "GigaChat"

    # Google Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # Сервис векторизации (отдельный FastAPI-проект)
    embedding_service_url: str = "http://host.docker.internal:8001"

    # Прокси для запросов к Gemini (опционально)
    # Формат: http://user:password@host:port
    proxy: str = ""

    # Ollama (локальная модель)
    # APP_PREFIX__AI__OLLAMA_BASE_URL=http://host.docker.internal:11434
    # APP_PREFIX__AI__OLLAMA_MODEL=qwen2.5:7b
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "qwen2.5:7b"

    # RAG параметры
    rag_top_k: int = 10
    rag_min_similarity: float = 0.3
    rag_relevance_threshold: float = 0.010


class RedisConfig(BaseModel):
    HOST: str = "localhost"
    PORT: int = 6379
    PASSWORD: str | None = None
    DB: int = 0

    # TTL
    ACCESS_TOKEN_TTL: int = 3600  # 1 час
    CART_SESSION_TTL: int = 604800  # 7 дней
    AI_CACHE_TTL: int = 86400  # 24 часа
    CATALOG_CACHE_TTL: int = 300  # 5 минут

    @property
    def url(self) -> str:
        if self.PASSWORD:
            return f"redis://:{self.PASSWORD}@{self.HOST}:{self.PORT}/{self.DB}"
        return f"redis://{self.HOST}:{self.PORT}/{self.DB}"


class LoggingConfig(BaseModel):
    level: str = "INFO"
    format: str = "%(asctime)s | %(name)s | %(levelname)s | %(message)s"
    datefmt: str = "%Y-%m-%d %H:%M:%S"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env.template", ".env"),
        case_sensitive=False,
        env_nested_delimiter="__",
        env_prefix="APP_PREFIX__",
    )

    run: RunConfig = RunConfig()
    api: ApiPrefix = ApiPrefix()
    db: DatabaseConfig
    access_token: AccessToken
    s3: S3Settings = S3Settings()
    admin: AdminConfig
    ai: AIConfig = AIConfig()
    redis: RedisConfig = RedisConfig()
    logging: LoggingConfig = LoggingConfig()


settings = Settings()
