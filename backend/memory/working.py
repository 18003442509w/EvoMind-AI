import json
from typing import Any

import redis.asyncio as redis

from config import settings

r = redis.from_url(settings.REDIS_URL, decode_responses=True)

WORKING_MEMORY_TTL = 1800  # 30 minutes


async def init_working_memory(session_id: str, initial_context: dict | None = None) -> dict:
    """Initialize a new working memory session."""
    key = f"wm:{session_id}"
    mem = {
        "session_id": session_id,
        "messages": [],
        "referenced_notes": [],
        "active_file": None,
        "reasoning_chain": [],
        "context_level": 0,  # progressive disclosure level
        "pinned_messages": [],  # anchor important decisions
        **(initial_context or {}),
    }
    await r.setex(key, WORKING_MEMORY_TTL, json.dumps(mem))
    return mem


async def get_working_memory(session_id: str) -> dict:
    """Retrieve current working memory."""
    key = f"wm:{session_id}"
    data = await r.get(key)
    if not data:
        return await init_working_memory(session_id)
    mem = json.loads(data)
    await r.expire(key, WORKING_MEMORY_TTL)
    return mem


async def add_message(session_id: str, role: str, content: str, metadata: dict | None = None):
    """Add a message to working memory."""
    mem = await get_working_memory(session_id)
    msg = {"role": role, "content": content, "metadata": metadata or {}}
    mem["messages"].append(msg)

    # Slide window: keep last 50 messages, anchor the first 5
    if len(mem["messages"]) > 55:
        anchored = mem["messages"][:5]
        recent = mem["messages"][-45:]
        mem["messages"] = anchored + recent

    await _save(session_id, mem)


async def anchor_message(session_id: str, message_index: int):
    """Pin a message so it won't be evicted."""
    mem = await get_working_memory(session_id)
    if message_index not in mem["pinned_messages"] and 0 <= message_index < len(mem["messages"]):
        mem["pinned_messages"].append(message_index)
    await _save(session_id, mem)


async def set_context_level(session_id: str, level: int):
    """Set progressive disclosure level (0-3)."""
    mem = await get_working_memory(session_id)
    mem["context_level"] = max(0, min(3, level))
    await _save(session_id, mem)


async def clear_working_memory(session_id: str):
    """End session and return summary for short-term memory."""
    mem = await get_working_memory(session_id)
    await r.delete(f"wm:{session_id}")

    # Generate session summary
    messages = mem.get("messages", [])
    summary_parts = []
    for msg in messages:
        if msg["role"] in ("user", "assistant"):
            summary_parts.append(f"[{msg['role']}]: {msg['content'][:200]}")

    return {
        "session_id": session_id,
        "message_count": len(messages),
        "summary": " | ".join(summary_parts[-10:]),
        "token_estimate": sum(len(m["content"]) // 4 for m in messages),
        "referenced_notes": mem.get("referenced_notes", []),
    }


async def _save(session_id: str, mem: dict):
    await r.setex(f"wm:{session_id}", WORKING_MEMORY_TTL, json.dumps(mem))
