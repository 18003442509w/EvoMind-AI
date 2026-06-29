from sqlalchemy import text
from neo4j import GraphDatabase

from config import settings
from models.database import async_session


async def query_graph(cypher: str) -> dict:
    """Execute a Cypher query against Neo4j knowledge graph."""
    try:
        driver = GraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
        )
        with driver.session() as session:
            result = session.run(cypher)
            records = [dict(r) for r in result]
        driver.close()
        return {"results": records, "count": len(records)}
    except Exception as e:
        return {"error": str(e)}


async def get_context(query: str, top_k: int = 5) -> dict:
    """Get knowledge base context via hybrid search."""
    # Reuse retrieval pipeline
    from engines.retrieval.bm25_search import bm25_search
    from engines.retrieval.vector_search import vector_search
    from engines.retrieval.rrf_fusion import rrf_fusion

    bm25_results = await bm25_search(query, top_k=10)
    vector_results = await vector_search(query, top_k=10)

    fused = rrf_fusion(bm25_results, vector_results, [], [])
    top = fused[:top_k]

    return {
        "query": query,
        "results": [
            {
                "slug": r["slug"],
                "title": r.get("title", ""),
                "summary": r.get("summary", ""),
                "score": r.get("rrf_score", 0),
            }
            for r in top
        ],
    }


async def get_note_content(slug: str) -> dict:
    """Get full content of a note by slug."""
    async with async_session() as session:
        result = await session.execute(
            text("SELECT slug, title, content, summary, tags, difficulty, digest_level, status FROM notes WHERE slug = :slug"),
            {"slug": slug},
        )
        row = result.fetchone()
        if not row:
            return {"error": f"Note not found: {slug}"}

        # Update access count
        await session.execute(
            text("UPDATE notes SET last_accessed_at = NOW(), access_count = access_count + 1 WHERE slug = :slug"),
            {"slug": slug},
        )
        await session.commit()

        return dict(row._mapping)
