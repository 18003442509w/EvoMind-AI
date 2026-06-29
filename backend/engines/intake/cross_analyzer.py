from typing import Any

import httpx

from config import settings
from models.database import async_session
from models.note import IntakeLog

CROSS_ANALYSIS_PROMPT = """You are a knowledge cross-analysis engine. Given:

1. NEW content being added to the knowledge base
2. EXISTING related notes in the knowledge base

Perform the following analysis and output as JSON:

{
  "similarities": [
    {
      "existing_note": "slug or title of existing note",
      "similarity": "high/medium/low",
      "comparison": "What the new content adds beyond the existing note (in Chinese, 1-2 sentences)"
    }
  ],
  "contradictions": [
    {
      "existing_note": "slug or title",
      "conflict_description": "Specific conflicting point (in Chinese)",
      "confidence": "high/medium/low",
      "resolution_suggestion": "How to resolve the conflict (in Chinese)"
    }
  ],
  "knowledge_gaps_filled": [
    {
      "gap_description": "What cognitive gap this fills (in Chinese, 1 sentence)",
      "related_topic": "the domain/concept area",
      "importance": "high/medium/low"
    }
  ],
  "suggestions": [
    {
      "action": "Suggested next action (in Chinese)",
      "type": "deep_read|code_implement|compare_with|explore_further",
      "target": "specific target (note slug, paper title, concept name)",
      "priority": 1-3
    }
  ]
}
"""


async def cross_analyze(
    new_content: str,
    new_title: str,
    existing_notes: list[dict],
) -> dict[str, Any]:
    """Analyze new content against existing knowledge base."""
    if not existing_notes:
        return {
            "similarities": [],
            "contradictions": [],
            "knowledge_gaps_filled": [],
            "suggestions": [
                {
                    "action": f"这是该领域的第一个知识点，建议后续深入学习 {new_title} 的相关概念",
                    "type": "explore_further",
                    "target": new_title,
                    "priority": 1,
                }
            ],
        }

    existing_context = "\n".join(
        f"- [{n.get('title', '')}]: {n.get('summary', '')[:200]}"
        for n in existing_notes[:10]
    )

    user_prompt = f"""NEW CONTENT:
Title: {new_title}
Content: {new_content[:3000]}

EXISTING RELATED NOTES:
{existing_context}

Please analyze the new content against the existing notes."""

    import json

    from openai import AsyncOpenAI

    client = AsyncOpenAI(
        api_key=settings.DEEPSEEK_API_KEY,
        base_url=settings.DEEPSEEK_BASE_URL,
    )

    response = await client.chat.completions.create(
        model=settings.AI_CHAT_MODEL,
        messages=[
            {"role": "system", "content": "You are a precise cross-analysis system. Always output valid JSON."},
            {"role": "user", "content": f"{CROSS_ANALYSIS_PROMPT}\n\n{user_prompt}"},
        ],
        temperature=0.3,
        max_tokens=4096,
        response_format={"type": "json_object"},
    )

    result = json.loads(response.choices[0].message.content)
    return result


async def update_intake_log(log_id: str, **kwargs):
    """Update intake log status."""
    async with async_session() as session:
        from sqlalchemy import text

        set_clause = ", ".join(f"{k} = :{k}" for k in kwargs)
        await session.execute(
            text(f"UPDATE intake_logs SET {set_clause} WHERE id = :id"),
            {"id": log_id, **kwargs},
        )
        await session.commit()
