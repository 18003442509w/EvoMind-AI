import math
from collections import defaultdict


class RetrievalEvaluator:
    """Evaluate retrieval quality using implicit and explicit feedback."""

    def __init__(self):
        self.metrics_storage: list[dict] = []

    def calculate_recall(self, retrieved_relevant: set[str], total_relevant: set[str]) -> float:
        """Recall = |retrieved ∩ relevant| / |relevant|"""
        if not total_relevant:
            return 0.0
        return len(retrieved_relevant & total_relevant) / len(total_relevant)

    def calculate_precision(self, retrieved_relevant: set[str], total_retrieved: int) -> float:
        """Precision = |retrieved relevant| / |retrieved|"""
        if total_retrieved == 0:
            return 0.0
        return len(retrieved_relevant) / total_retrieved

    def calculate_mrr(self, relevant_slugs: set[str], ranked_results: list[str]) -> float:
        """Mean Reciprocal Rank — position of first relevant result."""
        for i, slug in enumerate(ranked_results, start=1):
            if slug in relevant_slugs:
                return 1.0 / i
        return 0.0

    def calculate_ndcg(self, relevance_scores: dict[str, float], ranked_results: list[str], k: int = 10) -> float:
        """Normalized Discounted Cumulative Gain at K."""
        dcg = 0.0
        for i, slug in enumerate(ranked_results[:k], start=1):
            rel = relevance_scores.get(slug, 0)
            dcg += rel / math.log2(i + 1)

        # Ideal DCG: sort by relevance descending
        ideal_rels = sorted(relevance_scores.values(), reverse=True)[:k]
        idcg = sum(rel / math.log2(i + 2) for i, rel in enumerate(ideal_rels))

        return dcg / idcg if idcg > 0 else 0.0

    def calculate_hit_rate(self, relevant_slugs: set[str], ranked_results: list[str]) -> float:
        """At least one relevant result in top-k."""
        if not relevant_slugs:
            return 0.0
        return 1.0 if any(slug in relevant_slugs for slug in ranked_results) else 0.0

    def record_evaluation(self, query: str, metrics: dict):
        """Store an evaluation record."""
        self.metrics_storage.append({"query": query, "metrics": metrics, "timestamp": _now()})

    def get_aggregate_metrics(self) -> dict:
        """Get aggregate metrics from all stored evaluations."""
        if not self.metrics_storage:
            return {
                "recall_at_10": 0.0,
                "precision_at_10": 0.0,
                "mrr": 0.0,
                "ndcg_at_10": 0.0,
                "hit_rate": 0.0,
                "total_queries": 0,
            }

        n = len(self.metrics_storage)
        agg = {
            "recall_at_10": sum(m["metrics"].get("recall", 0) for m in self.metrics_storage) / n,
            "precision_at_10": sum(m["metrics"].get("precision", 0) for m in self.metrics_storage) / n,
            "mrr": sum(m["metrics"].get("mrr", 0) for m in self.metrics_storage) / n,
            "ndcg_at_10": sum(m["metrics"].get("ndcg", 0) for m in self.metrics_storage) / n,
            "hit_rate": sum(m["metrics"].get("hit_rate", 0) for m in self.metrics_storage) / n,
            "total_queries": n,
        }
        return agg

    def ablation_report(self, per_path_metrics: dict[str, dict]) -> dict:
        """Generate ablation report comparing different recall paths."""
        return {
            "bm25_only": per_path_metrics.get("bm25", {}),
            "vector_only": per_path_metrics.get("vector", {}),
            "graph_only": per_path_metrics.get("graph", {}),
            "rrf_fusion": per_path_metrics.get("rrf", {}),
            "rrf_cross_encoder": per_path_metrics.get("rrf_ce", {}),
        }


def _now():
    import time
    return time.time()


# Global evaluator instance
evaluator = RetrievalEvaluator()
