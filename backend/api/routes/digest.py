import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from engines.digest.socratic import generate_socratic_question
from engines.digest.thought_logger import record_thought, record_code_experiment
from models.database import get_db
from models.note import Note

router = APIRouter()


class DigestRequest(BaseModel):
    note_slug: str
    depth: str = "full"  # quick = L1-2, full = L1-4


class DigestResponse(BaseModel):
    note_slug: str
    current_level: int
    question: str
    evaluation: str
    history: list[dict]
    is_complete: bool
    conclusion: str


class AnswerRequest(BaseModel):
    note_slug: str
    answer: str
    code_experiment: str | None = None  # optional code submitted by user
    current_question: str | None = None  # 前端当前正在回答的问题，用于后端记录


@router.post("/start", response_model=DigestResponse)
async def start_digest(req: DigestRequest, db: AsyncSession = Depends(get_db)):
    """Start or continue a Socratic dialogue for a note."""

    result = await db.execute(
        text("SELECT slug, title, content, digest_level, extra_metadata FROM notes WHERE slug = :slug"),
        {"slug": req.note_slug},
    )
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Note not found")

    title = row.title
    content = row.content
    digest_history = row.extra_metadata.get("digest_history", []) if row.extra_metadata else []

    # Set max level based on depth
    max_level = 2 if req.depth == "quick" else 4

    socratic_result = await generate_socratic_question(
        concept_title=title,
        concept_content=content,
        digest_history=digest_history,
        current_level=1,
    )

    # 将首个问题保存到 extra_metadata.digest_history，确保后续 respond 能看到完整上下文
    extra_metadata = dict(row.extra_metadata) if row.extra_metadata else {}
    extra_metadata["digest_history"] = digest_history + [{
        "question": socratic_result["next_question"],
        "answer": "",  # 尚未回答
        "level": socratic_result["level"],
    }]
    extra_metadata["last_digest_session"] = _today()
    await db.execute(
        text("UPDATE notes SET extra_metadata = :meta WHERE slug = :slug"),
        {"meta": json.dumps(extra_metadata), "slug": req.note_slug},
    )
    await db.commit()

    return DigestResponse(
        note_slug=req.note_slug,
        current_level=socratic_result["level"],
        question=socratic_result["next_question"],
        evaluation="",
        history=digest_history[-10:],
        is_complete=socratic_result.get("is_complete", False),
        conclusion=socratic_result.get("conclusion", ""),
    )


@router.post("/respond", response_model=DigestResponse)
async def submit_response(req: AnswerRequest, db: AsyncSession = Depends(get_db)):
    """User answers a Socratic question, AI evaluates and asks the next one."""

    result = await db.execute(
        text("SELECT slug, title, content, digest_level, extra_metadata FROM notes WHERE slug = :slug"),
        {"slug": req.note_slug},
    )
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Note not found")

    title = row.title
    content = row.content
    current_digest_level = row.digest_level
    extra_metadata = dict(row.extra_metadata) if row.extra_metadata else {}
    digest_history: list[dict] = extra_metadata.get("digest_history", [])

    # 找到用户正在回答的是哪一道题
    # 优先级：前端传来的 current_question > history 中最后一条有 question 的记录
    current_q = req.current_question or ""
    last_level = 1
    if digest_history:
        last = digest_history[-1]
        if not current_q:
            current_q = last.get("question", "")
        last_level = last.get("level", 1)

    # 记录思考日志
    thought_path = record_thought(
        note_slug=req.note_slug,
        question=current_q,
        answer=req.answer,
        level=last_level,
        evaluation="",
    )

    # If user submitted code, save it
    if req.code_experiment:
        code_path = record_code_experiment(req.note_slug, req.code_experiment)

    # 更新对话历史
    digest_history.append({
        "question": current_q,
        "answer": req.answer,
        "level": last_level,
    })

    # 生成下一个问题（传入正确的当前级别）
    socratic_result = await generate_socratic_question(
        concept_title=title,
        concept_content=content,
        digest_history=digest_history,
        current_level=last_level,
    )

    # Update extra_metadata and digest level
    new_level = max(current_digest_level, socratic_result["level"])
    extra_metadata["digest_history"] = digest_history
    extra_metadata["last_digest_session"] = _today()

    await db.execute(
        text("UPDATE notes SET digest_level = :level, extra_metadata = :meta, last_reviewed_at = NOW() WHERE slug = :slug"),
        {"level": new_level, "meta": json.dumps(extra_metadata), "slug": req.note_slug},
    )
    await db.commit()

    return DigestResponse(
        note_slug=req.note_slug,
        current_level=socratic_result["level"],
        question=socratic_result["next_question"],
        evaluation=socratic_result.get("evaluation", ""),
        history=digest_history[-10:],
        is_complete=socratic_result.get("is_complete", False),
        conclusion=socratic_result.get("conclusion", ""),
    )


def _today() -> str:
    from datetime import date
    return str(date.today())
