from pydantic import Field
from pydantic_settings import BaseSettings


class S3Settings(BaseSettings):
    """Настройки S3/MinIO хранилища"""

    endpoint: str = Field(default="http://localhost:9000", description="URL MinIO сервера")
    access_key: str = Field(default="minioadmin", description="Access key для аутентификации")
    secret_key: str = Field(default="minioadmin", description="Secret key для аутентификации")
    bucket_name: str = Field(default="cigshop-files", description="Имя bucket для хранения файлов")
    region: str = Field(default="us-east-1", description="Регион (для MinIO можно оставить любой)")

    class Config:
        env_prefix = "APP_PREFIX__S3__"
        case_sensitive = False


# Инициализация настроек
s3_settings = S3Settings()
