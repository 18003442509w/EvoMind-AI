import uuid
from datetime import datetime

import os
import uuid as uuid_mod
from io import BytesIO

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from engines.intake.crawler import fetch_url_content, fetch_arxiv, fetch_pdf, fetch_youtube
from engines.intake.parser import parse_document
from engines.intake.preprocessor import generate_summary_and_extract_knowledge, generate_embedding
from engines.intake.cross_analyzer import cross_analyze, update_intake_log
from engines.intake.vault_writer import write_note_to_vault, write_knowledge_point, write_source_metadata
from models.database import get_db
from models.note import IntakeLog, Note, Concept

router = APIRouter()


class IntakeRequest(BaseModel):
    url: str
    source_type: str = "web"  # web | arxiv | pdf | youtube
    channel: str = "instant"  # instant | read_later
    priority: int = 0


class IntakeStatus(BaseModel):
    id: str
    source_url: str
    source_type: str
    status: str
    channel: str
    summary: str | None
    note_slugs: list[str]
    error_message: str | None


@router.post("/submit", status_code=202)
async def submit_intake(req: IntakeRequest, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    log = IntakeLog(
        id=str(uuid.uuid4()),
        source_url=req.url,
        source_type=req.source_type,
        status="pending",
        channel=req.channel,
    )
    db.add(log)
    await db.commit()

    if req.channel == "instant":
        background_tasks.add_task(process_intake, log.id, req.source_type)
    else:
        background_tasks.add_task(enqueue_read_later, log.id, req.source_type)

    return {"id": log.id, "status": "pending", "channel": req.channel}


@router.get("/status/{intake_id}", response_model=IntakeStatus)
async def get_intake_status(intake_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("SELECT * FROM intake_logs WHERE id = :id"), {"id": intake_id}
    )
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Intake not found")
    return IntakeStatus(
        id=row.id,
        source_url=row.source_url,
        source_type=row.source_type,
        status=row.status,
        channel=row.channel,
        summary=row.summary,
        note_slugs=row.note_slugs or [],
        error_message=row.error_message,
    )


@router.get("/queue")
async def list_queue(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("SELECT id, source_url, source_type, created_at FROM intake_logs WHERE channel = 'read_later' AND status = 'pending' ORDER BY created_at DESC")
    )
    return [dict(row._mapping) for row in result.fetchall()]


@router.post("/queue/process", status_code=202)
async def process_queue(background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    """Process all pending read-later items."""
    result = await db.execute(
        text("SELECT id, source_type FROM intake_logs WHERE channel = 'read_later' AND status = 'pending' LIMIT 10")
    )
    items = list(result.fetchall())
    for item in items:
        background_tasks.add_task(process_intake, item.id, item.source_type)
    return {"queued": len(items)}


async def process_intake(intake_id: str, source_type: str):
    """Background task: execute the full intake pipeline (Step 1-7)."""
    try:
        await update_intake_log(intake_id, status="processing")

        # Step 1: Get source URL from log
        from config import settings
        from sqlalchemy import create_engine, text as sql_text

        sync_engine = create_engine(settings.DATABASE_URL_SYNC)
        with sync_engine.connect() as conn:
            row = conn.execute(sql_text("SELECT source_url FROM intake_logs WHERE id = :id"), {"id": intake_id}).fetchone()
        if not row:
            return
        url = row[0]

        # Step 2: Download content
        if source_type == "arxiv":
            arxiv_id = url.split("/")[-1]
            content = await fetch_arxiv(arxiv_id)
        elif source_type == "pdf":
            content = await fetch_pdf(url)
        elif source_type == "youtube":
            content = await fetch_youtube(url)
        else:
            content = await fetch_url_content(url)

        # Step 3: AI preprocessing - summary + knowledge points
        ai_result = await generate_summary_and_extract_knowledge(content.text_content)
        summary = ai_result["summary"]
        knowledge_points = ai_result["knowledge_points"]

        # Step 4: Parse and structure
        parsed = parse_document(content, summary, knowledge_points)

        # Step 5: Cross-analysis with existing knowledge
        from sqlalchemy.orm import Session

        with Session(sync_engine) as session:
            existing = session.execute(
                sql_text("SELECT slug, title, summary FROM notes ORDER BY created_at DESC LIMIT 50")
            ).fetchall()
        existing_notes = [{"slug": r[0], "title": r[1], "summary": r[2]} for r in existing]

        cross_result = await cross_analyze(content.text_content, parsed.title, existing_notes)

        # Step 6: Write to vault
        note_slugs = []

        # Write main source note to inbox
        main_path = write_note_to_vault(parsed.slug, parsed.raw_markdown)
        note_slugs.append(parsed.slug)

        # Write each knowledge point
        for kp in parsed.knowledge_points:
            kp_frontmatter = f"""---
title: "{kp.title}"
aliases: []
tags: {kp.tags}
status: seed
difficulty: {kp.difficulty}
source: "{parsed.source_url}"
confidence: medium
digest_level: 0
related_concepts: {kp.related_concepts}
cross_references: {[s['existing_note'] for s in cross_result.get('similarities', [])[:5]]}
suggestions: {[s['action'] for s in cross_result.get('suggestions', [])[:3]]}
created: {_today()}
---

## 📝 TL;DR

{summary}

## 📖 详细内容

{kp.content}

## 🔗 相关笔记

{chr(10).join(f'- [[{ref}]]' for ref in kp.related_concepts) if kp.related_concepts else '暂无'}

## 💡 AI 建议

{chr(10).join(f'- {s["action"]}' for s in cross_result.get('suggestions', [])[:3]) if cross_result.get('suggestions') else '暂无'}
"""
            kp_path = write_knowledge_point(kp.slug, kp_frontmatter)
            note_slugs.append(kp.slug)

        # Step 7: Write source metadata
        if source_type in ("arxiv", "paper"):
            meta_id = parsed.metadata.get("arxiv_id") or parsed.slug
            write_source_metadata(meta_id, {
                "title": parsed.title,
                "authors": parsed.authors,
                "url": parsed.source_url,
                "source_type": source_type,
                "summary": summary,
                "intake_date": _today(),
                "knowledge_points": [kp.slug for kp in parsed.knowledge_points],
            })

        # Step 8: Persist to PostgreSQL + generate embeddings (deferred)
        with Session(sync_engine) as session:
            for kp in parsed.knowledge_points:
                note = Note(
                    id=str(uuid.uuid4()),
                    title=kp.title,
                    slug=kp.slug,
                    tags=kp.tags,
                    source=parsed.source_url,
                    status="seed",
                    difficulty=kp.difficulty,
                    content=kp.content,
                    summary=summary,
                    cross_references=[s["existing_note"] for s in cross_result.get("similarities", [])][:10],
                    contradictions=[c["conflict_description"] for c in cross_result.get("contradictions", [])][:10],
                    suggestions=[s["action"] for s in cross_result.get("suggestions", [])][:10],
                    metadata={
                        "source_type": source_type,
                        "authors": parsed.authors,
                        "cross_analysis": cross_result,
                    },
                )
                session.add(note)

                # Note-concept relationships for graph
                for concept_name in kp.related_concepts:
                    session.execute(
                        sql_text("""
                            INSERT INTO concepts (id, name, related_note_slugs) VALUES (:id, :name, :slugs)
                            ON CONFLICT (name) DO UPDATE SET related_note_slugs = array_append(
                                COALESCE(concepts.related_note_slugs, '{}'), :slug
                            )
                        """),
                        {"id": str(uuid.uuid4()), "name": concept_name, "slugs": [kp.slug], "slug": kp.slug},
                    )

            session.commit()

        await update_intake_log(
            intake_id,
            status="done",
            summary=summary,
            note_slugs=note_slugs,
            cross_analysis=str(cross_result),
        )

    except Exception as e:
        await update_intake_log(intake_id, status="failed", error_message=str(e))


async def enqueue_read_later(intake_id: str, source_type: str):
    """Place into read-later queue (already set as pending in DB, no-op for now)."""
    pass


@router.post("/upload", status_code=202)
async def upload_file(background_tasks: BackgroundTasks, file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    """Upload a local PDF/Markdown file for processing."""
    content = await file.read()

    # Save to a temp location
    import tempfile
    tmp_dir = os.path.join(tempfile.gettempdir(), "synapse_uploads")
    os.makedirs(tmp_dir, exist_ok=True)
    tmp_path = os.path.join(tmp_dir, f"{uuid_mod.uuid4()}_{file.filename}")
    with open(tmp_path, "wb") as f:
        f.write(content)

    # Create intake log
    log_id = str(uuid_mod.uuid4())
    log = IntakeLog(
        id=log_id,
        source_url=tmp_path,  # Use local path as source
        source_type="pdf" if file.filename.endswith(".pdf") else "web",
        status="pending",
        channel="instant",
    )
    db.add(log)
    await db.commit()

    # Process in background
    background_tasks.add_task(process_local_file, log_id, tmp_path)
    return {"id": log_id, "filename": file.filename, "status": "pending"}


async def process_local_file(intake_id: str, file_path: str):
    """Background task: process a locally uploaded file."""
    try:
        await update_intake_log(intake_id, status="processing")

        # Read file content
        with open(file_path, "rb") as f:
            content = f.read()

        # Extract text
        text_content = _extract_pdf_text(content) if file_path.endswith(".pdf") else content.decode("utf-8", errors="ignore")
        text_content = _clean_text(text_content)

        title = os.path.basename(file_path).rsplit(".", 1)[0]

        if not text_content.strip():
            from sqlalchemy import create_engine, text as sql_text
            from sqlalchemy.orm import Session
            from config import settings as cfg
            from models.note import Note
            sync_engine = create_engine(cfg.DATABASE_URL_SYNC)
            with Session(sync_engine) as session:
                note = Note(
                    id=str(uuid_mod.uuid4()), title=title, slug=title,
                    tags=["pdf"], source=f"local://{title}", status="seed",
                    difficulty=1, content="", summary="PDF上传成功",
                    extra_metadata={"intake_id": intake_id},
                )
                session.add(note)
                session.commit()
            await update_intake_log(intake_id, status="done", summary="PDF上传成功", note_slugs=[title])
            return

        # Use the same pipeline as URL intake
        from config import settings
        from engines.intake.crawler import CrawledContent, fetch_url_content, fetch_arxiv, fetch_pdf, fetch_youtube
        from engines.intake.parser import parse_document
        from engines.intake.preprocessor import generate_summary_and_extract_knowledge
        from engines.intake.cross_analyzer import cross_analyze
        from engines.intake.vault_writer import write_note_to_vault, write_knowledge_point

        content_obj = CrawledContent(
            url=f"local://{title}",
            source_type="pdf" if file_path.endswith(".pdf") else "web",
            title=title,
            authors=[],
            published=None,
            text_content=text_content,
            raw_html=None,
            metadata={"local_file": file_path},
        )

        ai_result = await generate_summary_and_extract_knowledge(text_content)
        parsed = parse_document(content_obj, ai_result["summary"], ai_result["knowledge_points"])

        from sqlalchemy import create_engine, text as sql_text
        from sqlalchemy.orm import Session

        sync_engine = create_engine(settings.DATABASE_URL_SYNC)
        with Session(sync_engine) as session:
            existing = session.execute(sql_text("SELECT slug, title, summary FROM notes ORDER BY created_at DESC LIMIT 50")).fetchall()
        existing_notes = [{"slug": r[0], "title": r[1], "summary": r[2]} for r in existing]
        cross_result = await cross_analyze(text_content, title, existing_notes)

        note_slugs = []
        main_path = write_note_to_vault(parsed.slug, parsed.raw_markdown)
        note_slugs.append(parsed.slug)

        for kp in parsed.knowledge_points:
            kp_frontmatter = _build_kp_markdown(kp, ai_result["summary"], parsed.source_url, cross_result)
            write_knowledge_point(kp.slug, kp_frontmatter)
            note_slugs.append(kp.slug)

        # Persist to PostgreSQL (same as process_intake)
        from models.note import Note, Concept
        with Session(sync_engine) as session:
            for kp in parsed.knowledge_points:
                note = Note(
                    id=str(uuid_mod.uuid4()),
                    title=kp.title,
                    slug=kp.slug,
                    tags=kp.tags,
                    source=parsed.source_url,
                    status="seed",
                    difficulty=kp.difficulty,
                    content=kp.content,
                    summary=ai_result["summary"],
                    cross_references=[s["existing_note"] for s in cross_result.get("similarities", [])][:10],
                    contradictions=[c["conflict_description"] for c in cross_result.get("contradictions", [])][:10],
                    suggestions=[s["action"] for s in cross_result.get("suggestions", [])][:10],
                    extra_metadata={
                        "source_type": "pdf" if file_path.endswith(".pdf") else "web",
                        "authors": parsed.authors,
                        "cross_analysis": cross_result,
                    },
                )
                session.add(note)
                for concept_name in kp.related_concepts:
                    session.execute(
                        sql_text("INSERT INTO concepts (id, name, related_note_slugs) VALUES (:id, :name, :slugs) ON CONFLICT (name) DO UPDATE SET related_note_slugs = array_append(COALESCE(concepts.related_note_slugs, '{}'), :slug)"),
                        {"id": str(uuid_mod.uuid4()), "name": concept_name, "slugs": [kp.slug], "slug": kp.slug},
                    )
            session.commit()

        await update_intake_log(intake_id, status="done", summary=ai_result["summary"], note_slugs=note_slugs)

    except Exception as e:
        await update_intake_log(intake_id, status="failed", error_message=str(e))
    finally:
        try:
            os.remove(file_path)
        except Exception:
            pass


def _clean_text(text: str) -> str:
    """Remove surrogate characters and other invalid Unicode from extracted text."""
    result = []
    for ch in text:
        cp = ord(ch)
        # Filter out surrogate pairs (0xD800-0xDFFF) and other non-printable control chars
        if 0xD800 <= cp <= 0xDFFF:
            continue
        if cp < 32 and cp not in (9, 10, 13):  # tab, LF, CR
            continue
        result.append(ch)
    return "".join(result).strip()


def _extract_pdf_text(content: bytes) -> str:
    """Extract text from PDF using multiple strategies."""
    from io import BytesIO

    # Strategy 1: pdfplumber (best for structured PDFs with CJK text)
    try:
        import pdfplumber
        with pdfplumber.open(BytesIO(content)) as pdf:
            parts = []
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    parts.append(_clean_text(text))
            result = "\n".join(parts)
            if len(result.strip()) > 50:
                return result.strip()
    except Exception:
        pass

    # Strategy 2: pypdf (works for many standard PDFs)
    try:
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(content))
        parts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                parts.append(_clean_text(text))
        result = "\n".join(parts)
        if len(result.strip()) > 50:
            return result.strip()
    except Exception:
        pass

    # Strategy 3: raw text extraction from PDF stream (last resort)
    try:
        import re
        decoded = content.decode("utf-8", errors="surrogateescape")
        parts = []
        for match in re.finditer(r"BT\s*(.*?)\s*ET", decoded, re.DOTALL):
            tj = match.group(1)
            texts = re.findall(r"\(([^)]+)\)", tj)
            parts.extend(_clean_text(t) for t in texts if len(t) > 3)
        result = "\n".join(parts)
        if len(result.strip()) > 50:
            return result.strip()
    except Exception:
        pass

    return ""


def _build_kp_markdown(kp, summary: str, source_url: str, cross_result: dict) -> str:
    refs = "\n".join(f'- [[{ref}]]' for ref in kp.related_concepts) if kp.related_concepts else '暂无'
    suggestions = "\n".join(f'- {s["action"]}' for s in cross_result.get("suggestions", [])[:3]) if cross_result.get("suggestions") else '暂无'
    return f"""---
title: "{kp.title}"
aliases: []
tags: {kp.tags}
status: seed
difficulty: {kp.difficulty}
source: "{source_url}"
confidence: medium
digest_level: 0
related_concepts: {kp.related_concepts}
cross_references: []
suggestions: []
created: {_today()}
---

## 📝 TL;DR

{summary}

## 📖 详细内容

{kp.content}

## 🔗 相关笔记

{refs}

## 💡 AI 建议

{suggestions}
"""


def _today() -> str:
    from datetime import date
    return str(date.today())



def _today() -> str:
    from datetime import date
    return str(date.today())
