from neo4j import GraphDatabase

from config import settings


async def graph_search(query: str, top_k: int = 15) -> list[dict]:
    """Knowledge graph traversal via Neo4j."""
    try:
        driver = GraphDatabase.driver(settings.NEO4J_URI, auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD))
    except Exception:
        return []

    cypher = """
    // Find concept nodes matching the query
    MATCH (c:Concept)
    WHERE toLower(c.name) CONTAINS toLower($query)
       OR toLower(c.description) CONTAINS toLower($query)
    WITH c
    LIMIT 5

    // 1-hop: notes directly linked to matching concepts
    OPTIONAL MATCH (c)<-[:INVOLVES_CONCEPT]-(n1:Note)
    WITH c, collect(distinct {slug: n1.slug, title: n1.title, hop: 1}) AS hop1

    // 2-hop: related concepts and their notes
    OPTIONAL MATCH (c)-[:RELATED_TO]-(rc:Concept)
    OPTIONAL MATCH (rc)<-[:INVOLVES_CONCEPT]-(n2:Note)
    WITH c, hop1, collect(distinct {slug: n2.slug, title: n2.title, hop: 2}) AS hop2

    // 3-hop: prerequisites
    OPTIONAL MATCH (c)-[:PREREQUISITE_OF]->(pc:Concept)
    OPTIONAL MATCH (pc)<-[:INVOLVES_CONCEPT]-(n3:Note)
    WITH hop1, hop2, collect(distinct {slug: n3.slug, title: n3.title, hop: 3}) AS hop3

    UNWIND (hop1 + hop2 + hop3) AS result
    WITH result
    WHERE result.slug IS NOT NULL
    RETURN result.slug AS slug, result.title AS title, min(result.hop) AS min_hop
    ORDER BY min_hop
    LIMIT $top_k
    """

    try:
        with driver.session() as session:
            results = session.run(cypher, query=query, top_k=top_k)
            records = list(results)

        return [
            {
                "slug": r["slug"],
                "title": r.get("title", ""),
                "summary": "",
                "content": "",
                "score": 1.0 / (r.get("min_hop", 1) + 0.5),
                "source": "graph",
                "min_hop": r.get("min_hop", 1),
            }
            for r in records
        ]
    except Exception:
        return []
    finally:
        driver.close()
