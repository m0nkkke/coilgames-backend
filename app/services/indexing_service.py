import logging
from dataclasses import dataclass
from datetime import datetime

import fitz  # PyMuPDF
from ai.embedding_service import embedding_client
from models.game_file import GameFile
from models.game_file_chunk import GameFileChunk
from services.s3_service import S3Service
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


# Константы чанкизации

# Минимальное количество символов на страницу
MIN_CHARS_PER_PAGE = 50

# Минимальная длина чанка — слишком короткие не индексируются
MIN_CHUNK_LENGTH = 100


# Структуры данных


@dataclass
class RawChunk:
    """Сырой чанк до векторизации."""

    chunk_index: int
    chunk_title: str | None
    content: str


@dataclass
class IndexingResult:
    """Результат индексации файла."""

    file_id: int
    success: bool
    chunks_created: int
    extracted_text_length: int
    needs_ocr: bool
    error: str | None = None


# Сервис индексации


class IndexingService:
    """
    Сервис индексации файлов правил игр для RAG-пайплайна.

    Процесс:
        1. Скачать PDF из S3
        2. Извлечь текст через PyMuPDF
        3. Если текст не извлечён (скан) — вернуть needs_ocr=True
        4. Чанкизация по заголовкам разделов
        5. Векторизация каждого чанка через embedding-сервис
        6. Сохранить чанки в БД
        7. Обновить GameFile.is_indexed
    """

    async def index_file(
        self,
        db: AsyncSession,
        s3: S3Service,
        file: GameFile,
    ) -> IndexingResult:
        """
        Индексировать файл правил.

        Args:
            db:   Сессия БД
            s3:   S3 сервис для скачивания файла
            file: Объект GameFile из БД

        Returns:
            IndexingResult с деталями результата
        """
        logger.info("Индексируем файл %d (%s)", file.file_id, file.original_filename)

        try:
            # 1. Скачать PDF из S3
            pdf_bytes = await s3.download_file(file.s3_path)

            # 2. Извлечь текст
            raw_text, page_texts = self._extract_text(pdf_bytes)
            extracted_length = len(raw_text)

            logger.info(
                "Файл %d: извлечено %d символов с %d страниц",
                file.file_id,
                extracted_length,
                len(page_texts),
            )

            # 3. Проверка скан или нет
            if self._is_scanned(page_texts):
                logger.warning("Файл %d выглядит как скан — текст не извлечён", file.file_id)
                await self._mark_file(db, file, is_indexed=False, text_length=0)
                return IndexingResult(
                    file_id=file.file_id,
                    success=False,
                    chunks_created=0,
                    extracted_text_length=0,
                    needs_ocr=True,
                )

            # 4. Чанкизация по заголовкам
            chunks = self._split_into_chunks(pdf_bytes)
            logger.info("Файл %d: создано %d чанков", file.file_id, len(chunks))

            if not chunks:
                logger.warning("Файл %d: чанки не созданы после разбивки", file.file_id)
                await self._mark_file(db, file, is_indexed=False, text_length=extracted_length)
                return IndexingResult(
                    file_id=file.file_id,
                    success=False,
                    chunks_created=0,
                    extracted_text_length=extracted_length,
                    needs_ocr=False,
                    error="Не удалось разбить текст на чанки",
                )

            # 5. Удалить старые чанки (переиндексация)
            await self._delete_old_chunks(db, file.file_id)

            # 6. Векторизовать и сохранить
            saved = await self._vectorize_and_save(db, file, chunks)

            # 7. Пометить файл как проиндексированный
            await self._mark_file(db, file, is_indexed=True, text_length=extracted_length)
            logger.info(
                "Индексация завершена | file_id=%d | чанков=%d | символов=%d",
                file.file_id,
                saved,
                extracted_length,
            )

            return IndexingResult(
                file_id=file.file_id,
                success=True,
                chunks_created=saved,
                extracted_text_length=extracted_length,
                needs_ocr=False,
            )

        except Exception as exc:
            logger.exception("Ошибка индексации файла %d: %s", file.file_id, exc)
            return IndexingResult(
                file_id=file.file_id,
                success=False,
                chunks_created=0,
                extracted_text_length=0,
                needs_ocr=False,
                error=str(exc),
            )

    # Извлечение текста

    def _extract_text(self, pdf_bytes: bytes) -> tuple[str, list[str]]:
        """
        Извлекает текст из PDF.

        Returns:
            (полный текст, список текстов по страницам)
        """
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_texts = [page.get_text() for page in doc]
        full_text = "\n".join(page_texts)
        doc.close()
        return full_text, page_texts

    def _is_scanned(self, page_texts: list[str]) -> bool:
        """
        Определяет скан ли документ по среднему количеству символов на страницу.
        """
        if not page_texts:
            return True
        avg_chars = sum(len(t) for t in page_texts) / len(page_texts)
        return avg_chars < MIN_CHARS_PER_PAGE

    # Чанкизация по заголовкам

    def _split_into_chunks(self, pdf_bytes: bytes) -> list[RawChunk]:
        """
        Разбивает PDF на смысловые чанки по заголовкам разделов.

        Стратегия:
        1. Извлекаем блоки текста с их размером шрифта
        2. Определяем порог размера шрифта для заголовков
        3. Каждый заголовок начинает новый чанк
        4. Если заголовков нет — разбиваем по страницам

        Returns:
            Список RawChunk, отсортированных по chunk_index
        """
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")

        # Сборка блоков: (текст, размер_шрифта, флаг_жирного)
        all_blocks: list[tuple[str, float, bool]] = []
        for page in doc:
            blocks = page.get_text("dict")["blocks"]
            for block in blocks:
                if block.get("type") != 0:  # 0 = текстовый блок
                    continue
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span["text"].strip()
                        if not text:
                            continue
                        size = span["size"]
                        is_bold = bool(span["flags"] & 2**4)
                        all_blocks.append((text, size, is_bold))

        doc.close()

        if not all_blocks:
            return []

        # Порог заголовка — шрифт крупнее среднего или жирный
        sizes = [s for _, s, _ in all_blocks]
        avg_size = sum(sizes) / len(sizes)
        heading_threshold = avg_size * 1.2

        # Группировка по заголовкам
        chunks: list[RawChunk] = []
        current_title: str | None = None
        current_lines: list[str] = []
        chunk_index = 0

        for text, size, is_bold in all_blocks:
            is_heading = size >= heading_threshold or (is_bold and size >= avg_size)

            if is_heading:
                # Сохранение предыдущего чанка
                if current_lines:
                    content = "\n".join(current_lines).strip()
                    if len(content) >= MIN_CHUNK_LENGTH:
                        chunks.append(
                            RawChunk(
                                chunk_index=chunk_index,
                                chunk_title=current_title,
                                content=content,
                            )
                        )
                        chunk_index += 1
                # Начало нового чанка
                current_title = text
                current_lines = []
            else:
                current_lines.append(text)

        # Конечный чанк
        if current_lines:
            content = "\n".join(current_lines).strip()
            if len(content) >= MIN_CHUNK_LENGTH:
                chunks.append(
                    RawChunk(
                        chunk_index=chunk_index,
                        chunk_title=current_title,
                        content=content,
                    )
                )

        # Нет заголовков — разбивка по страницам
        if not chunks:
            logger.info("Заголовки не найдены, разбиваем по страницам")
            chunks = self._split_by_pages(pdf_bytes)

        return chunks

    def _split_by_pages(self, pdf_bytes: bytes) -> list[RawChunk]:
        """Fallback: разбивает по страницам если заголовки не найдены."""
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        chunks = []
        for i, page in enumerate(doc):
            text = page.get_text().strip()
            if len(text) >= MIN_CHUNK_LENGTH:
                chunks.append(
                    RawChunk(
                        chunk_index=i,
                        chunk_title=f"Страница {i + 1}",
                        content=text,
                    )
                )
        doc.close()
        return chunks

    # Векторизация и сохранение

    async def _vectorize_and_save(
        self,
        db: AsyncSession,
        file: GameFile,
        chunks: list[RawChunk],
    ) -> int:
        """Векторизует чанки и сохраняет в БД."""
        saved = 0
        for raw in chunks:
            try:
                embedding = await embedding_client.vectorize(raw.content)
            except Exception as exc:
                logger.warning(
                    "Не удалось векторизовать чанк %d файла %d: %s",
                    raw.chunk_index,
                    file.file_id,
                    exc,
                )
                embedding = None

            chunk = GameFileChunk(
                file_id=file.file_id,
                game_id=file.game_id,
                chunk_index=raw.chunk_index,
                chunk_title=raw.chunk_title,
                content=raw.content,
                embedding=embedding,
            )
            db.add(chunk)
            saved += 1

        await db.commit()
        return saved

    # Вспомогательные методы

    @staticmethod
    async def _delete_old_chunks(db: AsyncSession, file_id: int) -> None:
        """Удаляет старые чанки при переиндексации."""
        await db.execute(delete(GameFileChunk).where(GameFileChunk.file_id == file_id))
        await db.commit()

    @staticmethod
    async def _mark_file(
        db: AsyncSession,
        file: GameFile,
        is_indexed: bool,
        text_length: int,
    ) -> None:
        """Обновляет флаги индексации в GameFile."""
        file.is_indexed = is_indexed
        file.extracted_text_length = text_length
        if is_indexed:
            file.indexed_at = datetime.utcnow()
        await db.commit()


indexing_service = IndexingService()
