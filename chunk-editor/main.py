"""
Chunk Editor — сервис ручной разметки чанков правил игр.
Читает/пишет напрямую в ту же БД что основной проект.

Запуск:
    pip install fastapi uvicorn sqlalchemy asyncpg python-dotenv httpx
    python main.py

Откройте: http://localhost:8002
"""

import logging
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Конфигурация

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://user:password@localhost:5432/cigshop")
EMBEDDING_SERVICE_URL = os.getenv("EMBEDDING_SERVICE_URL", "http://localhost:8001")
PORT = int(os.getenv("CHUNK_EDITOR_PORT", "8002"))

if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)

engine = create_async_engine(DATABASE_URL, echo=False, pool_size=5)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

app = FastAPI(title="Chunk Editor", version="1.0.0")

# Pydantic схемы


class ChunkUpdate(BaseModel):
    chunk_title: str | None = None
    content: str


class ChunkCreate(BaseModel):
    chunk_title: str | None = None
    content: str
    after_chunk_id: int | None = None  # вставить после этого чанка (None = в конец)


class ChunkSplit(BaseModel):
    chunk_id: int
    split_at: int  # позиция символа где разбить


class ChunkMerge(BaseModel):
    chunk_id_first: int
    chunk_id_second: int  # должен быть следующим по chunk_index


class ChunkReorder(BaseModel):
    chunk_ids: list[int]  # полный список id в новом порядке


# Вспомогательные функции


async def get_embedding(text: str) -> list[float] | None:
    """Получить embedding через embedding-сервис."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{EMBEDDING_SERVICE_URL}/vectorize",
                json={"text": text},
            )
            response.raise_for_status()
            return response.json()["embedding"]
    except Exception as exc:
        logger.warning("Не удалось получить embedding: %s", exc)
        return None


async def recalc_embedding(db: AsyncSession, chunk_id: int) -> bool:
    """Пересчитать embedding чанка после редактирования."""
    result = await db.execute(
        text("SELECT content FROM game_file_chunks WHERE id = :id"),
        {"id": chunk_id},
    )
    row = result.fetchone()
    if not row:
        return False

    embedding = await get_embedding(row[0])
    if embedding is None:
        return False

    await db.execute(
        text("UPDATE game_file_chunks SET embedding = :emb WHERE id = :id"),
        {"emb": str(embedding), "id": chunk_id},
    )
    await db.commit()
    return True


async def normalize_chunk_indexes(db: AsyncSession, file_id: int) -> None:
    """Перенумеровать chunk_index от 0 после изменений порядка/удаления."""
    result = await db.execute(
        text("SELECT id FROM game_file_chunks WHERE file_id = :fid ORDER BY chunk_index"),
        {"fid": file_id},
    )
    rows = result.fetchall()
    for i, row in enumerate(rows):
        await db.execute(
            text("UPDATE game_file_chunks SET chunk_index = :idx WHERE id = :id"),
            {"idx": i, "id": row[0]},
        )
    await db.commit()


# API эндпоинты


@app.get("/", response_class=HTMLResponse)
async def index():
    """Список файлов правил для разметки."""
    html_path = Path(__file__).parent / "editor.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


@app.get("/api/files")
async def list_files():
    """Все файлы типа rules/manual/quick_guide с количеством чанков."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            text("""
            SELECT
                gf.file_id,
                gf.original_filename,
                gf.file_type,
                gf.is_indexed,
                gf.indexed_at,
                gf.extracted_text_length,
                g.title  AS game_title,
                g.id     AS game_id,
                COUNT(c.id) AS chunk_count
            FROM game_files gf
            JOIN games g ON g.id = gf.game_id
            LEFT JOIN game_file_chunks c ON c.file_id = gf.file_id
            WHERE gf.file_type IN ('rules', 'manual', 'quick_guide')
            GROUP BY gf.file_id, g.title, g.id
            ORDER BY gf.is_indexed, g.title
        """)
        )
        rows = result.fetchall()

    return [
        {
            "file_id": r[0],
            "filename": r[1],
            "file_type": r[2],
            "is_indexed": r[3],
            "indexed_at": r[4].isoformat() if r[4] else None,
            "text_length": r[5],
            "game_title": r[6],
            "game_id": r[7],
            "chunk_count": r[8],
        }
        for r in rows
    ]


@app.get("/api/files/{file_id}/chunks")
async def get_chunks(file_id: int):
    """Все чанки файла в порядке следования."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            text("""
            SELECT id, chunk_index, chunk_title, content,
                   CASE WHEN embedding IS NOT NULL THEN true ELSE false END AS has_embedding
            FROM game_file_chunks
            WHERE file_id = :fid
            ORDER BY chunk_index
        """),
            {"fid": file_id},
        )
        rows = result.fetchall()

    return [
        {
            "id": r[0],
            "chunk_index": r[1],
            "chunk_title": r[2],
            "content": r[3],
            "has_embedding": r[4],
        }
        for r in rows
    ]


@app.put("/api/chunks/{chunk_id}")
async def update_chunk(chunk_id: int, data: ChunkUpdate):
    """Обновить текст/заголовок чанка и пересчитать embedding."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            text("SELECT id, file_id FROM game_file_chunks WHERE id = :id"),
            {"id": chunk_id},
        )
        row = result.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Чанк не найден")

        await db.execute(
            text("""
                UPDATE game_file_chunks
                SET chunk_title = :title, content = :content
                WHERE id = :id
            """),
            {"title": data.chunk_title, "content": data.content, "id": chunk_id},
        )
        await db.commit()

    # Пересчет embedding
    async with AsyncSessionLocal() as db:
        await recalc_embedding(db, chunk_id)

    return {"ok": True, "chunk_id": chunk_id}


@app.post("/api/files/{file_id}/chunks")
async def create_chunk(file_id: int, data: ChunkCreate):
    """Добавить новый чанк вручную."""
    async with AsyncSessionLocal() as db:
        # Получить game_id
        r = await db.execute(
            text("SELECT game_id FROM game_files WHERE file_id = :fid"),
            {"fid": file_id},
        )
        row = r.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Файл не найден")
        game_id = row[0]

        # Определить chunk_index
        if data.after_chunk_id:
            r2 = await db.execute(
                text("SELECT chunk_index FROM game_file_chunks WHERE id = :id"),
                {"id": data.after_chunk_id},
            )
            after_row = r2.fetchone()
            insert_index = (after_row[0] + 1) if after_row else 9999
            # Сдвинуть последующие
            await db.execute(
                text("""
                    UPDATE game_file_chunks
                    SET chunk_index = chunk_index + 1
                    WHERE file_id = :fid AND chunk_index >= :idx
                """),
                {"fid": file_id, "idx": insert_index},
            )
        else:
            r3 = await db.execute(
                text("SELECT COALESCE(MAX(chunk_index) + 1, 0) FROM game_file_chunks WHERE file_id = :fid"),
                {"fid": file_id},
            )
            insert_index = r3.scalar()

        result = await db.execute(
            text("""
                INSERT INTO game_file_chunks (file_id, game_id, chunk_index, chunk_title, content)
                VALUES (:fid, :gid, :idx, :title, :content)
                RETURNING id
            """),
            {
                "fid": file_id,
                "gid": game_id,
                "idx": insert_index,
                "title": data.chunk_title,
                "content": data.content,
            },
        )
        new_id = result.scalar()
        await db.commit()

    # Векторизация нового чанка
    async with AsyncSessionLocal() as db:
        await recalc_embedding(db, new_id)

    return {"ok": True, "chunk_id": new_id}


@app.delete("/api/chunks/{chunk_id}")
async def delete_chunk(chunk_id: int):
    """Удалить чанк и перенумеровать оставшиеся."""
    async with AsyncSessionLocal() as db:
        r = await db.execute(
            text("SELECT file_id FROM game_file_chunks WHERE id = :id"),
            {"id": chunk_id},
        )
        row = r.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Чанк не найден")
        file_id = row[0]

        await db.execute(
            text("DELETE FROM game_file_chunks WHERE id = :id"),
            {"id": chunk_id},
        )
        await db.commit()
        await normalize_chunk_indexes(db, file_id)

    return {"ok": True}


@app.post("/api/chunks/split")
async def split_chunk(data: ChunkSplit):
    """Разбить чанк на два по позиции символа."""
    async with AsyncSessionLocal() as db:
        r = await db.execute(
            text("SELECT file_id, game_id, chunk_index, chunk_title, content FROM game_file_chunks WHERE id = :id"),
            {"id": data.chunk_id},
        )
        row = r.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Чанк не найден")

        file_id, game_id, chunk_index, chunk_title, content = row

        if data.split_at <= 0 or data.split_at >= len(content):
            raise HTTPException(status_code=400, detail="Некорректная позиция разбивки")

        part1 = content[: data.split_at].strip()
        part2 = content[data.split_at :].strip()

        # Сдвинуть чанки после текущего
        await db.execute(
            text("""
                UPDATE game_file_chunks
                SET chunk_index = chunk_index + 1
                WHERE file_id = :fid AND chunk_index > :idx
            """),
            {"fid": file_id, "idx": chunk_index},
        )

        # Обновить текущий чанк
        await db.execute(
            text("UPDATE game_file_chunks SET content = :c WHERE id = :id"),
            {"c": part1, "id": data.chunk_id},
        )

        # Вставить второй чанк
        r2 = await db.execute(
            text("""
                INSERT INTO game_file_chunks (file_id, game_id, chunk_index, chunk_title, content)
                VALUES (:fid, :gid, :idx, :title, :content)
                RETURNING id
            """),
            {
                "fid": file_id,
                "gid": game_id,
                "idx": chunk_index + 1,
                "title": None,
                "content": part2,
            },
        )
        new_id = r2.scalar()
        await db.commit()

    # Пересчитать embeddings для обоих чанков
    async with AsyncSessionLocal() as db:
        await recalc_embedding(db, data.chunk_id)
        await recalc_embedding(db, new_id)

    return {"ok": True, "chunk_id_first": data.chunk_id, "chunk_id_second": new_id}


@app.post("/api/chunks/merge")
async def merge_chunks(data: ChunkMerge):
    """Объединить два соседних чанка."""
    async with AsyncSessionLocal() as db:
        r = await db.execute(
            text("SELECT file_id, chunk_index, chunk_title, content FROM game_file_chunks WHERE id = :id"),
            {"id": data.chunk_id_first},
        )
        first = r.fetchone()
        r2 = await db.execute(
            text("SELECT file_id, chunk_index, content FROM game_file_chunks WHERE id = :id"),
            {"id": data.chunk_id_second},
        )
        second = r2.fetchone()

        if not first or not second:
            raise HTTPException(status_code=404, detail="Один из чанков не найден")
        if first[0] != second[0]:
            raise HTTPException(status_code=400, detail="Чанки из разных файлов")

        file_id = first[0]
        merged_content = first[3].rstrip() + "\n\n" + second[2].lstrip()

        await db.execute(
            text("UPDATE game_file_chunks SET content = :c WHERE id = :id"),
            {"c": merged_content, "id": data.chunk_id_first},
        )
        await db.execute(
            text("DELETE FROM game_file_chunks WHERE id = :id"),
            {"id": data.chunk_id_second},
        )
        await db.commit()
        await normalize_chunk_indexes(db, file_id)

    # Пересчитать embedding объединённого чанка
    async with AsyncSessionLocal() as db:
        await recalc_embedding(db, data.chunk_id_first)

    return {"ok": True, "chunk_id": data.chunk_id_first}


@app.post("/api/files/{file_id}/reorder")
async def reorder_chunks(file_id: int, data: ChunkReorder):
    """Изменить порядок чанков — принимает полный список id в новом порядке."""
    async with AsyncSessionLocal() as db:
        for new_index, chunk_id in enumerate(data.chunk_ids):
            await db.execute(
                text("UPDATE game_file_chunks SET chunk_index = :idx WHERE id = :id AND file_id = :fid"),
                {"idx": new_index, "id": chunk_id, "fid": file_id},
            )
        await db.commit()

    return {"ok": True}


@app.post("/api/chunks/{chunk_id}/reindex")
async def reindex_chunk(chunk_id: int):
    """Принудительно пересчитать embedding одного чанка."""
    async with AsyncSessionLocal() as db:
        ok = await recalc_embedding(db, chunk_id)
    if not ok:
        raise HTTPException(status_code=500, detail="Не удалось пересчитать embedding")
    return {"ok": True}


# Запуск

if __name__ == "__main__":
    import uvicorn

    logger.info("Chunk Editor запущен на http://localhost:%d", PORT)
    uvicorn.run(app, host="0.0.0.0", port=PORT)
