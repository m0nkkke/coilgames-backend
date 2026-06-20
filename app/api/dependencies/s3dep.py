import logging
from typing import Annotated

from core.config import settings
from fastapi import Depends
from services.s3_service import S3Service

logger = logging.getLogger(__name__)

# Глобальный экземпляр S3 сервиса
_s3_service: S3Service | None = None


def get_s3_service() -> S3Service:
    global _s3_service

    if _s3_service is None:
        cfg = settings.s3
        _s3_service = S3Service(
            endpoint=cfg.endpoint,
            access_key=cfg.access_key,
            secret_key=cfg.secret_key,
            bucket_name=cfg.bucket_name,
            region=cfg.region,
            public_endpoint=cfg.public_endpoint,
        )

    return _s3_service


S3Dependency = Annotated[S3Service, Depends(get_s3_service)]


async def init_s3_bucket() -> None:
    """Инициализация S3 bucket при старте приложения."""
    try:
        s3_service = get_s3_service()
        await s3_service.ensure_bucket_exists()
        logger.info("S3 bucket '%s' готов к использованию", settings.s3.bucket_name)
    except Exception as e:
        # Не падаем при старте — логируем ERROR и продолжаем
        # Приложение запустится, но загрузка файлов будет недоступна
        logger.error("Не удалось инициализировать S3 bucket '%s': %s", settings.s3.bucket_name, e)
