import asyncio
import time

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from engines.retrieval.query_analyzer import analyze_query
from engines.retrieval.bm25_search import bm25_search
from engines.retrieval.vector_search import vector_search
from engines.retrieval.graph_search import graph_search
from engines.retrieval.recency_search import recency_search
from engines.retrieval.rrf_fusion import rrf_fusion
from engines.retrieval.reranker import cross_encode_rerank
from engines.retrieval.graph_rag import enrich_with_graph_context
from models.database import get_db, async_session
from models.note import SearchLog

router = APIRouter()


class SearchRequest(BaseModel):
    query: str
    top_k: int = 10
    use_graph_rag: bool = True
    use_agentic: bool = False


class SearchResult(BaseModel):
    slug: str
    title: str
    summary: str
    score: float
    sources: list[str]
    graph_context: list[dict]


class SearchResponse(BaseModel):
    results: list[dict]
    latency_ms: float
    intent: str
    recall_counts: dict
    cache_hit: bool = False


@router.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest, db: AsyncSession = Depends(get_db)):
    """
    Full retrieval pipeline:
    1. Query intent analysis
    2. 4-way parallel recall (BM25 + Vector + Graph + Recency)
    3. RRF fusion
    4. Cross-Encoder rerank
    5. Graph RAG context enrichment
    6. Log query for eval
    """
    t_start = time.perf_counter()

    # Step 1: Analyze query intent
    intent, weights = analyze_query(req.query)

    # Step 2: 4-way parallel recall
    bm25_task = bm25_search(req.query, top_k=20)
    vector_task = vector_search(req.query, top_k=20)
    graph_task = graph_search(req.query, top_k=15)
    recency_task = recency_search(req.query, top_k=10)

    bm25_results, vector_results, graph_results, recency_results = await asyncio.gather(
        bm25_task, vector_task, graph_task, recency_task
    )

    recall_counts = {
        "bm25": len(bm25_results),
        "vector": len(vector_results),
        "graph": len(graph_results),
        "recency": len(recency_results),
    }

    # Step 3: RRF fusion
    fused = rrf_fusion(bm25_results, vector_results, graph_results, recency_results)

    # Step 4: Cross-Encoder rerank
    reranked = await cross_encode_rerank(req.query, fused, top_k=req.top_k)

    # Step 5: Graph RAG enrichment
    if req.use_graph_rag:
        reranked = await enrich_with_graph_context(reranked)

    # Agentic RAG: if enabled, AI can request a second retrieval round
    if req.use_agentic and len(reranked) < 3:
        # Second pass with relaxed constraints
        bm25_2 = await bm25_search(req.query, top_k=10)
        fused_2 = rrf_fusion(bm25_2, [], [], [])
        reranked = await cross_encode_rerank(req.query, fused_2, top_k=req.top_k)
        if req.use_graph_rag:
            reranked = await enrich_with_graph_context(reranked)

    latency_ms = round((time.perf_counter() - t_start) * 1000, 1)

    # Step 6: Log for eval
    results_slugs = [r["slug"] for r in reranked]
    log = SearchLog(
        query=req.query,
        intent=intent.value,
        results=[{"slug": r["slug"], "score": r.get("cross_score", r.get("rrf_score", 0))} for r in reranked],
        latency_ms=latency_ms,
    )
    db.add(log)
    await db.commit()

    return SearchResponse(
        results=reranked,
        latency_ms=latency_ms,
        intent=intent.value,
        recall_counts=recall_counts,
    )


@router.get("/notes")
async def list_notes(db: AsyncSession = Depends(get_db)):
    """List all ingested notes for the digest dropdown and dashboard."""
    result = await db.execute(
        text("SELECT slug, title, summary, tags, difficulty, digest_level, status, created_at FROM notes ORDER BY created_at DESC LIMIT 200")
    )
    return [dict(r._mapping) for r in result.fetchall()]


@router.get("/notes/{slug}")
async def get_note(slug: str, db: AsyncSession = Depends(get_db)):
    """Get full content of a single note."""
    result = await db.execute(
        text("SELECT * FROM notes WHERE slug = :slug"),
        {"slug": slug},
    )
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Note not found")
    # Update access count
    await db.execute(
        text("UPDATE notes SET last_accessed_at = NOW(), access_count = access_count + 1 WHERE slug = :slug"),
        {"slug": slug},
    )
    await db.commit()
    r = dict(row._mapping)
    r.pop("embedding", None)
    return r


from fastapi import HTTPException


from sqlalchemy import text
