import asyncio
import logging
import mimetypes
from typing import BinaryIO

import aioboto3
from botocore.config import Config
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class S3Service:
    """Асинхронный сервис для работы с S3-совместимым хранилищем (MinIO)"""

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        bucket_name: str,
        region: str = "us-east-1",
        public_endpoint: str | None = None,
    ):
        """
        Инициализация S3 сервиса

        Args:
            endpoint: URL MinIO сервера (например, 'http://localhost:9000')
            access_key: Access key для аутентификации
            secret_key: Secret key для аутентификации
            bucket_name: Имя bucket для хранения файлов
            region: Регион (для MinIO можно оставить любой)
        """
        self.endpoint = endpoint
        self.access_key = access_key
        self.secret_key = secret_key
        self.bucket_name = bucket_name
        self.region = region
        self.endpoint = endpoint
        self.public_endpoint = public_endpoint or endpoint

        self.session = aioboto3.Session(aws_access_key_id=access_key, aws_secret_access_key=secret_key, region_name=region)

    def _get_client(self):
        """Создает async context manager для S3 клиента"""
        return self.session.client("s3", endpoint_url=self.endpoint, config=Config(signature_version="s3v4"))

    def get_public_url(self, object_name: str) -> str:
        """Публичный URL для открытого bucket"""
        return f"{self.public_endpoint}/{self.bucket_name}/{object_name}"

    async def set_bucket_public(self) -> None:
        """Устанавливает публичную политику чтения для bucket"""
        import json

        policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": "*",
                    "Action": ["s3:GetObject"],
                    "Resource": [f"arn:aws:s3:::{self.bucket_name}/*"],
                }
            ],
        }
        async with self._get_client() as s3:
            await s3.put_bucket_policy(Bucket=self.bucket_name, Policy=json.dumps(policy))
            logger.info("Bucket '%s' настроен как публичный", self.bucket_name)

    async def ensure_bucket_exists(self) -> None:
        async with self._get_client() as s3:
            try:
                await s3.head_bucket(Bucket=self.bucket_name)
                logger.info("Bucket '%s' уже существует", self.bucket_name)
            except ClientError as e:
                error_code = e.response.get("Error", {}).get("Code")
                if error_code == "404":
                    await s3.create_bucket(Bucket=self.bucket_name)
                    logger.info("Bucket '%s' создан", self.bucket_name)
                else:
                    raise

        await self.set_bucket_public()

    async def upload_file(self, file_data: bytes, object_name: str, content_type: str | None = None) -> str:
        """
        Загружает файл в S3

        Args:
            file_data: Данные файла в виде bytes
            object_name: Имя объекта в S3 (путь к файлу)
            content_type: MIME-тип файла (определяется автоматически, если не указан)

        Returns:
            str: Имя загруженного объекта
        """
        if content_type is None:
            content_type = mimetypes.guess_type(object_name)[0] or "application/octet-stream"

        async with self._get_client() as s3:
            try:
                await s3.put_object(Bucket=self.bucket_name, Key=object_name, Body=file_data, ContentType=content_type)

                logger.info("Файл '%s' загружен в S3", object_name)
                return object_name

            except ClientError as e:
                logger.error("Ошибка загрузки файла '%s': %s", object_name, e)
                raise

    async def upload_fileobj(self, file_obj: BinaryIO, object_name: str, content_type: str | None = None) -> str:
        """
        Загружает файл из file-like объекта

        Args:
            file_obj: File-like объект (например, UploadFile из FastAPI)
            object_name: Имя объекта в S3
            content_type: MIME-тип файла

        Returns:
            str: Имя загруженного объекта
        """
        file_data = await asyncio.to_thread(file_obj.read)
        return await self.upload_file(file_data, object_name, content_type)

    async def download_file(self, object_name: str) -> bytes:
        """
        Скачивает файл из S3

        Args:
            object_name: Имя объекта в S3

        Returns:
            bytes: Содержимое файла
        """
        async with self._get_client() as s3:
            try:
                response = await s3.get_object(Bucket=self.bucket_name, Key=object_name)

                async with response["Body"] as stream:
                    data = await stream.read()

                logger.debug("Файл '%s' скачан из S3", object_name)
                return data

            except ClientError as e:
                logger.error("Ошибка скачивания файла '%s': %s", object_name, e)
                raise

    async def download_file_to_path(self, object_name: str, file_path: str) -> str:
        """
        Скачивает файл из S3 на диск

        Args:
            object_name: Имя объекта в S3
            file_path: Путь для сохранения файла

        Returns:
            str: Путь к сохраненному файлу
        """
        data = await self.download_file(object_name)

        await asyncio.to_thread(self._write_file, file_path, data)
        logger.debug("Файл '%s' сохранён в '%s'", object_name, file_path)
        return file_path

    @staticmethod
    def _write_file(path: str, data: bytes):
        """Вспомогательный метод для записи файла"""
        with open(path, "wb") as f:
            f.write(data)

    async def delete_file(self, object_name: str) -> None:
        """
        Удаляет файл из S3

        Args:
            object_name: Имя объекта в S3
        """
        async with self._get_client() as s3:
            try:
                await s3.delete_object(Bucket=self.bucket_name, Key=object_name)
                logger.info("Файл '%s' удалён из S3", object_name)

            except ClientError as e:
                logger.error("Ошибка удаления файла '%s': %s", object_name, e)
                raise

    async def file_exists(self, object_name: str) -> bool:
        """
        Проверяет существование файла в S3

        Args:
            object_name: Имя объекта в S3

        Returns:
            bool: True, если файл существует
        """
        async with self._get_client() as s3:
            try:
                await s3.head_object(Bucket=self.bucket_name, Key=object_name)
                return True
            except ClientError:
                return False

    async def list_files(self, prefix: str = "") -> list[str]:
        """
        Получает список файлов в bucket

        Args:
            prefix: Префикс для фильтрации (например, 'images/')

        Returns:
            list: Список имен объектов
        """
        async with self._get_client() as s3:
            try:
                response = await s3.list_objects_v2(Bucket=self.bucket_name, Prefix=prefix)

                if "Contents" not in response:
                    return []

                return [obj["Key"] for obj in response["Contents"]]

            except ClientError as e:
                logger.error("Ошибка получения списка файлов (prefix='%s'): %s", prefix, e)
                raise

    async def get_file_info(self, object_name: str) -> dict:
        """
        Получает информацию о файле

        Args:
            object_name: Имя объекта в S3

        Returns:
            dict: Информация о файле
        """
        async with self._get_client() as s3:
            try:
                response = await s3.head_object(Bucket=self.bucket_name, Key=object_name)

                return {
                    "size": response.get("ContentLength"),
                    "content_type": response.get("ContentType"),
                    "last_modified": response.get("LastModified"),
                    "etag": response.get("ETag"),
                    "metadata": response.get("Metadata", {}),
                }

            except ClientError as e:
                logger.error("Ошибка получения информации о файле '%s': %s", object_name, e)
                raise

    async def copy_file(self, source_object: str, destination_object: str) -> str:
        """
        Копирует файл внутри S3

        Args:
            source_object: Исходный объект
            destination_object: Целевой объект

        Returns:
            str: Имя скопированного объекта
        """
        async with self._get_client() as s3:
            try:
                await s3.copy_object(
                    Bucket=self.bucket_name, CopySource={"Bucket": self.bucket_name, "Key": source_object}, Key=destination_object
                )
                logger.info("Файл '%s' скопирован в '%s'", source_object, destination_object)
                return destination_object

            except ClientError as e:
                logger.error("Ошибка копирования '%s': %s", source_object, e)
                raise


# Пример использования в FastAPI
if __name__ == "__main__":
    import asyncio

    async def main():
        # Инициализация сервиса
        s3_service = S3Service(
            endpoint="http://localhost:9000", access_key="minioadmin", secret_key="minioadmin", bucket_name="my-files"
        )

        # Создание bucket
        await s3_service.ensure_bucket_exists()

    asyncio.run(main())
