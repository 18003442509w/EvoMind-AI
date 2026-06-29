from sqlalchemy import text

from models.database import async_session


async def bm25_search(query: str, top_k: int = 20) -> list[dict]:
    """PostgreSQL full-text search using ts_rank."""
    async with async_session() as session:
        result = await session.execute(
            text("""
                SELECT slug, title, summary, content,
                       ts_rank(
                           to_tsvector('english', coalesce(title, '') || ' ' || coalesce(content, '')),
                           plainto_tsquery('english', :query)
                       ) AS rank
                FROM notes
                WHERE to_tsvector('english', coalesce(title, '') || ' ' || coalesce(content, ''))
                      @@ plainto_tsquery('english', :query)
                ORDER BY rank DESC
                LIMIT :top_k
            """),
            {"query": query, "top_k": top_k},
        )

        return [
            {
                "slug": row.slug,
                "title": row.title,
                "summary": row.summary,
                "content": row.content[:500],
                "score": float(row.rank),
                "source": "bm25",
            }
            for row in result.fetchall()
        ]
