import httpx

from config import settings


async def cross_encode_rerank(query: str, candidates: list[dict], top_k: int = 10) -> list[dict]:
    """Re-rank candidates using Cross-Encoder (BGE-Reranker-v2)."""
    if not candidates:
        return []

    documents = [
        f"{c.get('title', '')}\n{c.get('summary', '')}\n{c.get('content', '')[:500]}"
        for c in candidates
    ]

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{settings.RERANKER_URL}/rerank",
                json={"query": query, "documents": documents, "top_k": top_k},
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return candidates[:top_k]

    reranked = []
    for i, (idx, score) in enumerate(zip(data["indices"], data["scores"])):
        item = candidates[idx].copy()
        item["cross_score"] = score
        item["rank"] = i + 1
        reranked.append(item)

    return reranked
