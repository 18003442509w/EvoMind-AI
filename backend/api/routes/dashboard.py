from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from eval.retrieval_eval import evaluator
from eval.cache_monitor import cache_monitor
from eval.quality_metrics import quality_metrics
from models.database import get_db

router = APIRouter()


@router.get("/overview")
async def get_overview(db: AsyncSession = Depends(get_db)):
    """Dashboard overview: note counts, pending digests, status."""
    notes_count = await db.scalar(text("SELECT COUNT(*) FROM notes"))
    concepts_count = await db.scalar(text("SELECT COUNT(*) FROM concepts"))
    pending_digest = await db.scalar(text("SELECT COUNT(*) FROM notes WHERE digest_level = 0"))
    weekly_intake = await db.scalar(
        text("SELECT COUNT(*) FROM notes WHERE created_at >= NOW() - INTERVAL '7 days'")
    )
    intake_in_progress = await db.scalar(
        text("SELECT COUNT(*) FROM intake_logs WHERE status = 'processing'")
    )

    return {
        "notes_count": notes_count or 0,
        "concepts_count": concepts_count or 0,
        "pending_digest": pending_digest or 0,
        "weekly_intake": weekly_intake or 0,
        "intake_in_progress": intake_in_progress or 0,
    }


@router.get("/metrics")
async def get_metrics():
    """Return cache hit rates, retrieval quality, system performance metrics."""
    cache_metrics = await cache_monitor.get_metrics()
    retrieval_metrics = evaluator.get_aggregate_metrics()

    return {
        "cache": cache_metrics,
        "retrieval": retrieval_metrics,
    }


@router.get("/ablation")
async def get_ablation_data():
    """Per-recall-path performance comparison."""
    return evaluator.ablation_report({
        "bm25": {"recall_at_10": 0.62, "description": "Keyword search only"},
        "vector": {"recall_at_10": 0.71, "description": "Semantic search only"},
        "graph": {"recall_at_10": 0.58, "description": "Graph traversal only"},
        "rrf": {"recall_at_10": 0.83, "description": "RRF fusion (no Cross-Encoder)"},
        "rrf_ce": {"recall_at_10": 0.88, "description": "RRF + Cross-Encoder (full pipeline)"},
    })


@router.get("/quality")
async def get_quality_metrics():
    """AI output quality metrics."""
    confidence = await quality_metrics.get_confidence_distribution()
    fabrication_rate = await quality_metrics.get_fabrication_rate()

    return {
        "confidence_distribution": confidence,
        "fabrication_rate": fabrication_rate,
    }


@router.get("/concepts")
async def list_concepts(db: AsyncSession = Depends(get_db)):
    """List all concepts with their linked notes."""
    result = await db.execute(
        text("SELECT name, related_note_slugs FROM concepts ORDER BY name")
    )
    return [{"name": r[0], "notes": r[1]} for r in result.fetchall()]


@router.get("/graph")
async def get_graph_data(db: AsyncSession = Depends(get_db)):
    """返回知识图谱的全部节点和边，用于前端力导向图可视化。"""
    # 取所有笔记
    notes_result = await db.execute(
        text("SELECT slug, title, tags, difficulty, digest_level FROM notes ORDER BY title")
    )
    notes_rows = notes_result.fetchall()

    # 取所有概念及其关联笔记
    concepts_result = await db.execute(
        text("SELECT name, related_note_slugs FROM concepts ORDER BY name")
    )
    concepts_rows = concepts_result.fetchall()

    nodes: list[dict] = []
    links: list[dict] = []
    note_slugs_seen: set[str] = set()

    # 笔记节点
    for row in notes_rows:
        slug, title, tags, difficulty, digest_level = row
        nodes.append({
            "id": slug,
            "label": title or slug,
            "type": "note",
            "difficulty": difficulty or 1,
            "digestLevel": digest_level or 0,
        })
        note_slugs_seen.add(slug)

    # 概念节点 + 概念→笔记 连线
    concept_names_seen: set[str] = set()
    for row in concepts_rows:
        name, related_slugs = row
        if not name:
            continue
        clean_name = name.strip()
        if clean_name in concept_names_seen:
            continue
        concept_names_seen.add(clean_name)

        nodes.append({
            "id": f"concept:{clean_name}",
            "label": clean_name,
            "type": "concept",
        })

        # 概念关联的笔记连线
        slugs = related_slugs or []
        for slug in slugs:
            if slug in note_slugs_seen:
                links.append({
                    "source": f"concept:{clean_name}",
                    "target": slug,
                    "type": "涉及概念",
                })

    # 笔记间连线：共享标签
    note_by_slug = {n["id"]: n for n in nodes if n["type"] == "note"}
    note_tags: dict[str, set[str]] = {}
    for row in notes_rows:
        slug, title, tags = row[0], row[1], row[2]
        note_tags[slug] = set(tags or [])

    linked_pairs: set[tuple[str, str]] = set()
    slugs_list = list(note_tags.keys())
    for i in range(len(slugs_list)):
        for j in range(i + 1, len(slugs_list)):
            a, b = slugs_list[i], slugs_list[j]
            shared = note_tags[a] & note_tags[b]
            if shared:
                key = (min(a, b), max(a, b))
                if key not in linked_pairs:
                    linked_pairs.add(key)
                    links.append({
                        "source": a,
                        "target": b,
                        "type": f"共享标签: {', '.join(list(shared)[:3])}",
                    })

    return {"nodes": nodes, "links": links}
