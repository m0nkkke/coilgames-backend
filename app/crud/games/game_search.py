import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class GameSearchCRUD:
    """CRUD для гибридного поиска игр (векторный + FTS через RRF)."""

    def __init__(self, embedding_service_url: str):
        self.embedding_service_url = embedding_service_url.rstrip("/")

    async def vectorize_text(self, query: str) -> list[float]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.embedding_service_url}/vectorize",
                json={"text": query},
            )
            response.raise_for_status()
            return response.json()["embedding"]

    async def search_games(
        self,
        db: AsyncSession,
        query: str,
        limit: int = 10,
        min_similarity: float = 0.3,
        only_available: bool = True,
    ) -> list[dict]:
        """
        Гибридный поиск: векторный (cosine) + FTS, объединённые через RRF.
        Сигнатура не изменилась — RAGPipeline менять не нужно.
        """
        query_vector = await self.vectorize_text(query)

        sql = text("""
            WITH
            -- Канал 1: векторный поиск
            vector_ranked AS (
                SELECT
                    g.id,
                    1 - (ge.embedding <=> :query_vector) AS vec_similarity,
                    ROW_NUMBER() OVER (
                        ORDER BY ge.embedding <=> :query_vector
                    ) AS rank
                FROM games g
                INNER JOIN game_embeddings ge ON g.id = ge.game_id
                WHERE
                    (:only_available = false OR g.is_available = true)
                    AND (1 - (ge.embedding <=> :query_vector)) >= :min_similarity
            ),

            -- Канал 2: полнотекстовый поиск
            fts_ranked AS (
                SELECT
                    g.id,
                    ts_rank_cd(g.fts_vector, query) AS fts_score,
                    ROW_NUMBER() OVER (
                        ORDER BY ts_rank_cd(g.fts_vector, query) DESC
                    ) AS rank
                FROM games g,
                     websearch_to_tsquery('russian', :query_text) query
                WHERE
                    (:only_available = false OR g.is_available = true)
                    AND g.fts_vector @@ query
            ),

            -- RRF: объединяем ранги обоих каналов
            rrf AS (
                SELECT
                    COALESCE(v.id, f.id)                     AS id,
                    COALESCE(v.vec_similarity, 0)            AS vec_similarity,
                    COALESCE(f.fts_score, 0)                 AS fts_score,
                    COALESCE(1.0 / (60 + v.rank), 0) +
                    COALESCE(1.0 / (60 + f.rank), 0)         AS rrf_score
                FROM vector_ranked v
                FULL OUTER JOIN fts_ranked f ON v.id = f.id
            )

            SELECT
                g.id,
                g.title,
                g.slug,
                g.full_description,
                g.base_price,
                g.is_on_sale,
                g.sale_price,
                g.is_available,
                rrf.rrf_score       AS similarity,
                rrf.vec_similarity,
                rrf.fts_score
            FROM rrf
            INNER JOIN games g ON g.id = rrf.id
            ORDER BY rrf.rrf_score DESC
            LIMIT :limit
        """)

        result = await db.execute(
            sql,
            {
                "query_vector": str(query_vector),
                "query_text": query,
                "min_similarity": min_similarity,
                "only_available": only_available,
                "limit": limit,
            },
        )
        rows = result.fetchall()

        return [
            {
                "id": row.id,
                "title": row.title,
                "slug": row.slug,
                "full_description": row.full_description,
                "base_price": float(row.base_price) if row.base_price else None,
                "is_on_sale": row.is_on_sale,
                "sale_price": float(row.sale_price) if row.sale_price else None,
                "is_available": row.is_available,
                "similarity": float(row.similarity),  # rrf_score — читается в RAGPipeline
                "_vec_similarity": float(row.vec_similarity),
                "_fts_score": float(row.fts_score),
            }
            for row in rows
        ]

    async def get_similar_games(
        self,
        db: AsyncSession,
        game_id: int,
        limit: int = 5,
        only_available: bool = True,
    ) -> list[dict]:
        """Похожие игры — чистый векторный поиск, query_text здесь нет."""
        sql = text("""
            WITH source AS (
                SELECT embedding FROM game_embeddings WHERE game_id = :game_id
            )
            SELECT
                g.id, g.title, g.slug, g.full_description,
                g.base_price, g.is_on_sale, g.sale_price,
                1 - (ge.embedding <=> (SELECT embedding FROM source)) AS similarity
            FROM games g
            INNER JOIN game_embeddings ge ON g.id = ge.game_id
            WHERE
                g.id != :game_id
                AND (:only_available = false OR g.is_available = true)
            ORDER BY ge.embedding <=> (SELECT embedding FROM source)
            LIMIT :limit
        """)
        result = await db.execute(
            sql,
            {
                "game_id": game_id,
                "only_available": only_available,
                "limit": limit,
            },
        )
        rows = result.fetchall()

        return [
            {
                "id": row.id,
                "title": row.title,
                "slug": row.slug,
                "full_description": row.full_description,
                "base_price": float(row.base_price) if row.base_price else None,
                "is_on_sale": row.is_on_sale,
                "sale_price": float(row.sale_price) if row.sale_price else None,
                "similarity": float(row.similarity),
            }
            for row in rows
        ]

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.embedding_service_url}/health")
                return response.status_code == 200
        except Exception:
            return False
