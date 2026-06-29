from neo4j import GraphDatabase

from config import settings


async def enrich_with_graph_context(top_results: list[dict], max_context: int = 5) -> list[dict]:
    """Enrich top results with 1-2 hop neighbor context from knowledge graph."""

    slugs = [r["slug"] for r in top_results[:max_context]]
    if not slugs:
        return top_results

    try:
        driver = GraphDatabase.driver(settings.NEO4J_URI, auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD))
    except Exception:
        return top_results

    neighbor_contexts: dict[str, list] = {}

    cypher = """
    UNWIND $slugs AS slug
    MATCH (n:Note {slug: slug})
    OPTIONAL MATCH (n)-[:INVOLVES_CONCEPT]->(c:Concept)
    OPTIONAL MATCH (c)<-[:INVOLVES_CONCEPT]-(related:Note)
    WHERE related.slug <> n.slug
    WITH n, related, c
    RETURN n.slug AS source_slug,
           related.slug AS neighbor_slug,
           related.title AS neighbor_title,
           related.summary AS neighbor_summary,
           c.name AS concept_name
    LIMIT 50
    """

    try:
        with driver.session() as session:
            results = session.run(cypher, slugs=slugs)

            for r in results:
                slug = r["source_slug"]
                if slug not in neighbor_contexts:
                    neighbor_contexts[slug] = []
                if r["neighbor_slug"]:
                    neighbor_contexts[slug].append({
                        "slug": r["neighbor_slug"],
                        "title": r["neighbor_title"],
                        "summary": (r["neighbor_summary"] or "")[:200],
                        "concept": r["concept_name"],
                    })
    except Exception:
        neighbor_contexts = {}
    finally:
        driver.close()

    for item in top_results:
        item["graph_context"] = neighbor_contexts.get(item["slug"], [])

    return top_results
