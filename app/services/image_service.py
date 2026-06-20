"""
Сервис для работы с изображениями
"""

import logging

from models.image import Image
from services.s3_service import S3Service

logger = logging.getLogger(__name__)


class ImageService:
    def __init__(self, s3_service: S3Service):
        self.s3_service = s3_service

    def enrich_with_url(self, image: Image) -> Image:
        """Добавляет публичный URL к изображению"""
        if not image.url.startswith("http"):
            image.temp_url = self.s3_service.get_public_url(image.url)
        else:
            image.temp_url = image.url
        return image

    def enrich_list_with_urls(self, images: list[Image]) -> list[Image]:
        """Добавляет публичные URL ко всем изображениям"""
        for image in images:
            self.enrich_with_url(image)
        return images

    def get_image_url(self, s3_path: str) -> str:
        """Получить публичный URL для пути в S3"""
        if s3_path.startswith("http"):
            return s3_path
        return self.s3_service.get_public_url(s3_path)

    async def delete_s3_file(self, s3_path: str) -> bool:
        """Удалить файл из S3"""
        if s3_path.startswith("http"):
            return False
        try:
            await self.s3_service.delete_file(s3_path)
            return True
        except Exception as e:
            logger.error("Ошибка при удалении файла из S3 '%s': %s", s3_path, e)
            return False

    @staticmethod
    def is_s3_path(path: str) -> bool:
        return not path.startswith("http")


def get_image_service(s3_service: S3Service) -> ImageService:
    return ImageService(s3_service)
