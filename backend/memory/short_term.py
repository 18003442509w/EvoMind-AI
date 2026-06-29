import json
import uuid
from datetime import datetime, timedelta

import redis.asyncio as redis
from sqlalchemy import text

from config import settings
from models.database import async_session

r = redis.from_url(settings.REDIS_URL, decode_responses=True)

SHORT_TERM_TTL = 604800  # 7 days in seconds
MAX_ST_ENTRIES = 30


async def store_session_summary(session_id: str, summary: dict):
    """Store a session summary in short-term memory (Redis + PostgreSQL)."""
    key = f"st:session:{session_id}"
    entry = {
        "id": str(uuid.uuid4()),
        "session_id": session_id,
        "content": summary["summary"],
        "message_count": summary["message_count"],
        "token_estimate": summary["token_estimate"],
        "referenced_notes": summary.get("referenced_notes", []),
        "created_at": datetime.utcnow().isoformat(),
    }

    # Redis cache
    await r.setex(key, SHORT_TERM_TTL, json.dumps(entry))

    # PostgreSQL persistence
    async with async_session() as session:
        await session.execute(
            text("""
                INSERT INTO memory_summaries (id, tier, session_id, content, token_count, expires_at)
                VALUES (:id, 'short_term', :session_id, :content, :tokens, :expires)
            """),
            {
                "id": entry["id"],
                "session_id": session_id,
                "content": json.dumps(entry),
                "tokens": summary["token_estimate"],
                "expires": datetime.utcnow() + timedelta(days=7),
            },
        )
        await session.commit()

    # Trim old entries if exceeding max
    await _trim_short_term()


async def get_recent_context() -> list[dict]:
    """Retrieve recent short-term memories for context injection."""
    entries = []

    # Try Redis first
    keys = await r.keys("st:session:*")
    for key in sorted(keys, reverse=True)[:10]:
        data = await r.get(key)
        if data:
            entries.append(json.loads(data))

    return entries


async def get_recent_notes(days: int = 7) -> list[str]:
    """Get slugs of recently modified/accessed notes."""
    async with async_session() as session:
        result = await session.execute(
            text("""
                SELECT slug FROM notes
                WHERE updated_at >= NOW() - (:days || ' days')::INTERVAL
                   OR last_accessed_at >= NOW() - (:days || ' days')::INTERVAL
                ORDER BY COALESCE(last_accessed_at, updated_at) DESC
                LIMIT 20
            """),
            {"days": str(days)},
        )
        return [r[0] for r in result.fetchall()]


async def get_pending_digests() -> list[dict]:
    """Get notes that have been added but not yet digested."""
    async with async_session() as session:
        result = await session.execute(
            text("""
                SELECT slug, title, digest_level, created_at FROM notes
                WHERE digest_level = 0 AND status = 'seed'
                ORDER BY created_at DESC
                LIMIT 10
            """)
        )
        return [{"slug": r[0], "title": r[1], "digest_level": r[2], "created_at": str(r[3])} for r in result.fetchall()]


async def _trim_short_term():
    """Keep only the most recent MAX_ST_ENTRIES entries."""
    async with async_session() as session:
        await session.execute(
            text("""
                DELETE FROM memory_summaries
                WHERE tier = 'short_term' AND id NOT IN (
                    SELECT id FROM memory_summaries
                    WHERE tier = 'short_term'
                    ORDER BY created_at DESC
                    LIMIT :limit
                )
            """),
            {"limit": MAX_ST_ENTRIES},
        )
        await session.commit()
