import json
from typing import Any

from openai import AsyncOpenAI

from config import settings

client = AsyncOpenAI(
    api_key=settings.DEEPSEEK_API_KEY,
    base_url=settings.DEEPSEEK_BASE_URL,
)

SUMMARY_PROMPT = """You are an expert knowledge curator. Given an article, produce:

1. A concise TL;DR summary in Chinese (200-300 characters)
2. The main knowledge points extracted (3-8 items), each with:
   - title: the concept name
   - content: a clear explanation in markdown (2-3 paragraphs)
   - tags: relevant tags
   - difficulty: 1 (beginner) to 5 (advanced)
   - related_concepts: list of related concept names

Output as JSON:
{
  "summary": "TL;DR in Chinese...",
  "knowledge_points": [
    {
      "title": "Concept Name",
      "content": "Explanation in markdown...",
      "tags": ["tag1", "tag2"],
      "difficulty": 3,
      "related_concepts": ["Related A", "Related B"]
    }
  ]
}
"""


async def generate_summary_and_extract_knowledge(text_content: str) -> dict[str, Any]:
    """Step 1-4: Generate summary and extract knowledge points from raw text."""
    truncated = text_content[:16000]

    response = await client.chat.completions.create(
        model=settings.AI_CHAT_MODEL,
        messages=[
            {"role": "system", "content": "You are a precise knowledge extraction system. Always output valid JSON."},
            {"role": "user", "content": f"{SUMMARY_PROMPT}\n\nArticle:\n{truncated}"},
        ],
        temperature=0.3,
        max_tokens=4096,
        response_format={"type": "json_object"},
    )

    content = response.choices[0].message.content
    result = json.loads(content)

    return {
        "summary": result.get("summary", ""),
        "knowledge_points": result.get("knowledge_points", []),
        "tokens_used": response.usage.total_tokens if response.usage else 0,
    }


async def generate_embedding(text: str) -> list[float]:
    """Generate vector embedding for a text."""
    response = await client.embeddings.create(
        model="deepseek-chat",
        input=text[:8000],
    )
    return response.data[0].embedding
