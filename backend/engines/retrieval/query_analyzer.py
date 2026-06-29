from enum import Enum


class QueryIntent(str, Enum):
    EXACT_LOOKUP = "exact_lookup"       # Find a specific note
    CONCEPT_UNDERSTANDING = "concept"    # Understand a concept
    RELATION_EXPLORE = "relation"        # Explore relationships
    COMPREHENSIVE = "comprehensive"      # Full domain understanding


INTENT_PATTERNS = {
    QueryIntent.EXACT_LOOKUP: [
        "找", "定位", "在哪里", "哪篇", "那篇", "查找", "笔记", "文件",
        "find", "where", "locate", "which note",
    ],
    QueryIntent.RELATION_EXPLORE: [
        "关系", "区别", "对比", "联系", "相似", "共同", "差异",
        "vs", "versus", "compare", "difference", "relationship",
    ],
    QueryIntent.CONCEPT_UNDERSTANDING: [
        "是什么", "什么意思", "解释", "定义", "概念",
        "what is", "explain", "define", "definition", "meaning",
    ],
}


def analyze_query(query: str) -> tuple[QueryIntent, dict]:
    """Analyze user query intent and return routing weights."""
    query_lower = query.lower()

    scores = {intent: 0.0 for intent in QueryIntent}

    for intent, patterns in INTENT_PATTERNS.items():
        for pattern in patterns:
            if pattern in query_lower:
                scores[intent] += 0.2
                break

    # Default: comprehensive if no clear signal
    if all(s < 0.1 for s in scores.values()):
        intent = QueryIntent.COMPREHENSIVE
    else:
        intent = max(scores, key=scores.get)

    # Route weights for 4 recall paths
    weights = {
        "bm25": 1.0,
        "vector": 1.0,
        "graph": 0.5,
        "recency": 0.3,
    }

    match intent:
        case QueryIntent.EXACT_LOOKUP:
            weights = {"bm25": 1.5, "vector": 0.5, "graph": 0.2, "recency": 0.3}
        case QueryIntent.CONCEPT_UNDERSTANDING:
            weights = {"bm25": 0.8, "vector": 1.2, "graph": 0.8, "recency": 0.2}
        case QueryIntent.RELATION_EXPLORE:
            weights = {"bm25": 0.3, "vector": 0.5, "graph": 1.5, "recency": 0.1}
        case QueryIntent.COMPREHENSIVE:
            weights = {"bm25": 1.0, "vector": 1.0, "graph": 1.0, "recency": 0.5}

    return intent, weights
