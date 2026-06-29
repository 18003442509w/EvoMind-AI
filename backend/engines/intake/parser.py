import re
from dataclasses import dataclass


@dataclass
class ParsedDocument:
    title: str
    slug: str
    tags: list[str]
    authors: list[str]
    source_url: str
    source_type: str
    summary: str
    knowledge_points: list["KnowledgePoint"]
    raw_markdown: str
    metadata: dict


@dataclass
class KnowledgePoint:
    title: str
    slug: str
    content: str  # markdown
    tags: list[str]
    difficulty: int  # 1-5
    related_concepts: list[str]


def generate_slug(title: str, max_len: int = 80) -> str:
    """Generate a URL-friendly slug from a title."""
    slug = title.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug.strip("-")[:max_len]


def extract_tags(text: str) -> list[str]:
    """Simple keyword-based tag extraction from text content."""
    keyword_map = {
        "transformer": ["ml", "transformers"],
        "attention": ["ml", "transformers", "attention"],
        "diffusion": ["ml", "generative-models", "diffusion"],
        "gradient": ["ml", "optimization"],
        "neural": ["ml", "neural-networks"],
        "reinforcement": ["ml", "reinforcement-learning"],
        "bayesian": ["math", "probability"],
        "linear algebra": ["math", "linear-algebra"],
        "calculus": ["math", "calculus"],
        "algorithm": ["cs", "algorithms"],
        "compiler": ["cs", "compilers"],
        "database": ["cs", "databases"],
    }

    tags = set()
    lower = text.lower()
    for keyword, tag_list in keyword_map.items():
        if keyword in lower:
            tags.update(tag_list)

    return sorted(tags) if tags else ["general"]


def parse_document(raw: "CrawledContent", ai_summary: str, ai_knowledge_points: list[dict]) -> ParsedDocument:
    """Assemble crawled content + AI output into a structured ParsedDocument."""
    from .crawler import CrawledContent

    title = raw.title or "Untitled"
    slug = generate_slug(title)
    tags = extract_tags(raw.text_content)

    kps = []
    for kp in ai_knowledge_points:
        kp_slug = generate_slug(kp.get("title", "point"))
        kps.append(
            KnowledgePoint(
                title=kp.get("title", "Knowledge Point"),
                slug=kp_slug,
                content=kp.get("content", ""),
                tags=kp.get("tags", tags),
                difficulty=kp.get("difficulty", 2),
                related_concepts=kp.get("related_concepts", []),
            )
        )

    frontmatter = f"""---
title: "{title}"
aliases: []
tags: {tags}
status: seed
difficulty: {max((kp.difficulty for kp in kps), default=2)}
source: "{raw.url}"
source_type: {raw.source_type}
authors: {raw.authors}
published: {raw.published or ''}
created: {_today()}
confidence: medium
digest_level: 0
---

## 📝 TL;DR

{ai_summary}
"""

    return ParsedDocument(
        title=title,
        slug=slug,
        tags=tags,
        authors=raw.authors,
        source_url=raw.url,
        source_type=raw.source_type,
        summary=ai_summary,
        knowledge_points=kps,
        raw_markdown=frontmatter + "\n" + raw.text_content,
        metadata=raw.metadata,
    )


def _today() -> str:
    from datetime import date

    return str(date.today())
