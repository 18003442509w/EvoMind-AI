from sqlalchemy import text

from engines.intake.preprocessor import generate_embedding
from models.database import async_session


async def vector_search(query: str, top_k: int = 20) -> list[dict]:
    """Dense retrieval using pgvector cosine similarity."""
    try:
        query_embedding = await generate_embedding(query)
    except Exception:
        return []

    embedding_str = "[" + ",".join(str(v) for v in query_embedding) + "]"

    async with async_session() as session:
        result = await session.execute(
            text("""
                SELECT slug, title, summary, content,
                       1 - (embedding <=> :embedding::vector) AS similarity
                FROM notes
                WHERE embedding IS NOT NULL
                ORDER BY embedding <=> :embedding::vector
                LIMIT :top_k
            """),
            {"embedding": embedding_str, "top_k": top_k},
        )

        return [
            {
                "slug": row.slug,
                "title": row.title,
                "summary": row.summary,
                "content": row.content[:500],
                "score": float(row.similarity),
                "source": "vector",
            }
            for row in result.fetchall()
        ]
