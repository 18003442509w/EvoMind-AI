from sqlalchemy import text

from models.database import async_session


async def recency_search(query: str, top_k: int = 10) -> list[dict]:
    """Recency-weighted search: boost recently created/accessed notes."""
    async with async_session() as session:
        result = await session.execute(
            text("""
                SELECT slug, title, summary, content,
                       (CASE
                           WHEN last_accessed_at IS NOT NULL THEN
                               1.0 / (EXTRACT(EPOCH FROM (NOW() - last_accessed_at)) / 86400.0 + 1)
                           ELSE 0.1
                       END)
                       * (CASE WHEN access_count > 0 THEN LOG(2, access_count + 2) ELSE 0.5 END)
                       AS recency_score
                FROM notes
                WHERE title ILIKE '%' || :query || '%'
                   OR summary ILIKE '%' || :query || '%'
                ORDER BY recency_score DESC
                LIMIT :top_k
            """),
            {"query": query, "top_k": top_k},
        )

        return [
            {
                "slug": row.slug,
                "title": row.title,
                "summary": row.summary,
                "content": row.content[:500] if row.content else "",
                "score": float(row.recency_score),
                "source": "recency",
            }
            for row in result.fetchall()
        ]
