def rrf_fusion(
    bm25_results: list[dict],
    vector_results: list[dict],
    graph_results: list[dict],
    recency_results: list[dict],
    k: int = 60,
    output_top_k: int = 30,
) -> list[dict]:
    """Reciprocal Rank Fusion across 4 recall paths."""

    scores: dict[str, float] = {}
    docs: dict[str, dict] = {}

    for rank, item in enumerate(bm25_results, start=1):
        slug = item["slug"]
        scores[slug] = scores.get(slug, 0) + 1.0 / (k + rank)
        docs[slug] = {**item, "sources": [item["source"]]}

    for rank, item in enumerate(vector_results, start=1):
        slug = item["slug"]
        scores[slug] = scores.get(slug, 0) + 1.0 / (k + rank)
        if slug in docs:
            docs[slug]["sources"].append(item["source"])
            docs[slug]["score"] = max(docs[slug]["score"], item["score"])
        else:
            docs[slug] = {**item, "sources": [item["source"]]}

    for rank, item in enumerate(graph_results, start=1):
        slug = item["slug"]
        scores[slug] = scores.get(slug, 0) + 1.0 / (k + rank)
        if slug in docs:
            docs[slug]["sources"].append(item["source"])
        else:
            docs[slug] = {**item, "sources": [item["source"]]}

    for rank, item in enumerate(recency_results, start=1):
        slug = item["slug"]
        scores[slug] = scores.get(slug, 0) + 1.0 / (k + rank)
        if slug in docs:
            docs[slug]["sources"].append(item["source"])
        else:
            docs[slug] = {**item, "sources": [item["source"]]}

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:output_top_k]

    return [
        {
            **docs[slug],
            "rrf_score": score,
        }
        for slug, score in ranked
    ]
