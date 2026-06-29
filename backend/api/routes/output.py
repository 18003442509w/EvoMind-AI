from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from engines.output.weekly_digest import generate_weekly_digest
from engines.output.domain_map import generate_domain_map
from engines.output.tutorial_gen import generate_tutorial
from engines.output.flashcard_gen import generate_flashcards
from models.database import get_db

router = APIRouter()


class WeeklyDigestResponse(BaseModel):
    week: str
    insights: list[str]
    concept_graph_mermaid: str
    recommended_reading: list[str]
    learned_section: str
    still_confused: str
    raw_markdown: str
    file_path: str


class DomainMapResponse(BaseModel):
    domain: str
    concept_tree: dict
    coverage_heatmap: dict
    learning_path: list[dict]
    knowledge_gaps: list[dict]


@router.post("/weekly-digest", response_model=WeeklyDigestResponse)
async def create_weekly_digest(db: AsyncSession = Depends(get_db)):
    """Generate this week's learning summary from recent notes."""

    result = await db.execute(
        text("""
            SELECT title, content, summary, created_at FROM notes
            WHERE created_at >= NOW() - INTERVAL '7 days'
            ORDER BY created_at DESC
        """)
    )
    notes = [{"title": r.title, "content": r.content[:1000]} for r in result.fetchall()]

    digest = await generate_weekly_digest(notes)
    return WeeklyDigestResponse(**digest)


@router.post("/domain-map", response_model=DomainMapResponse)
async def create_domain_map(domain: str, db: AsyncSession = Depends(get_db)):
    """Generate a domain knowledge map."""

    notes_result = await db.execute(
        text("SELECT title, difficulty, digest_level, summary FROM notes WHERE :domain = ANY(tags)"),
        {"domain": domain},
    )
    notes = [dict(r._mapping) for r in notes_result.fetchall()]

    concepts_result = await db.execute(
        text("SELECT name, description FROM concepts WHERE domain = :domain"),
        {"domain": domain},
    )
    concepts = [dict(r._mapping) for r in concepts_result.fetchall()]

    result = await generate_domain_map(domain, notes, concepts)
    return DomainMapResponse(domain=domain, **result)


@router.post("/tutorial")
async def create_tutorial(note_slug: str, db: AsyncSession = Depends(get_db)):
    """Generate a code tutorial from a digested concept."""

    result = await db.execute(
        text("SELECT title, content, digest_level FROM notes WHERE slug = :slug"),
        {"slug": note_slug},
    )
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Note not found")

    if row.digest_level < 2:
        raise HTTPException(status_code=400, detail="Note must be digested to at least Level 2 before generating a tutorial")

    tutorial = await generate_tutorial(note_slug, row.content, row.title)
    return tutorial


@router.post("/flashcards")
async def create_flashcards(note_slug: str, db: AsyncSession = Depends(get_db)):
    """Generate Anki flashcards from a note."""

    result = await db.execute(
        text("SELECT title, content FROM notes WHERE slug = :slug"),
        {"slug": note_slug},
    )
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Note not found")

    cards = await generate_flashcards(note_slug, row.content, row.title)
    return {"note_slug": note_slug, "cards": cards, "count": len(cards)}
