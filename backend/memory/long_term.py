from sqlalchemy import text
from neo4j import GraphDatabase

from config import settings
from models.database import async_session


async def retrieve_long_term_context(query: str, max_results: int = 10) -> list[dict]:
    """Retrieve relevant context from long-term memory (PostgreSQL + Neo4j)."""

    # PostgreSQL: search notes by semantic similarity or keyword
    async with async_session() as session:
        pg_result = await session.execute(
            text("""
                SELECT slug, title, summary, digest_level, difficulty, tags
                FROM notes
                WHERE title ILIKE '%' || :query || '%'
                   OR summary ILIKE '%' || :query || '%'
                ORDER BY updated_at DESC
                LIMIT :limit
            """),
            {"query": query, "limit": max_results},
        )
        notes = [dict(r._mapping) for r in pg_result.fetchall()]

    # Neo4j: get concept relationships
    note_slugs = [n["slug"] for n in notes]
    graph_relations = {}

    if note_slugs:
        try:
            driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
            )
            with driver.session() as session:
                result = session.run(
                    """
                    UNWIND $slugs AS slug
                    MATCH (n:Note {slug: slug})-[r]-(m:Note)
                    RETURN n.slug AS source, type(r) AS rel_type, m.slug AS target
                    LIMIT 50
                    """,
                    slugs=note_slugs,
                )
                for record in result:
                    src = record["source"]
                    if src not in graph_relations:
                        graph_relations[src] = []
                    graph_relations[src].append({
                        "type": record["rel_type"],
                        "target": record["target"],
                    })
            driver.close()
        except Exception:
            pass

    for note in notes:
        note["graph_relations"] = graph_relations.get(note["slug"], [])

    return notes


async def store_weekly_downgrade():
    """Weekly: downgrade short-term memories to long-term (summarize and prune)."""
    async with async_session() as session:
        # Find expired short-term entries
        result = await session.execute(
            text("""
                SELECT id, content FROM memory_summaries
                WHERE tier = 'short_term' AND expires_at < NOW()
            """)
        )
        expired = list(result.fetchall())

        for row in expired:
            # Summarize and store as long-term
            await session.execute(
                text("""
                    UPDATE memory_summaries
                    SET tier = 'long_term', expires_at = NULL,
                        content = LEFT(:content, 500)
                    WHERE id = :id
                """),
                {"id": row[0], "content": row[1]},
            )

        await session.commit()
        return len(expired)
