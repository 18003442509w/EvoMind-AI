import json

from openai import AsyncOpenAI

from config import settings

client = AsyncOpenAI(
    api_key=settings.DEEPSEEK_API_KEY,
    base_url=settings.DEEPSEEK_BASE_URL,
)


async def generate_domain_map(domain: str, notes: list[dict], concepts: list[dict]) -> dict:
    """Generate a domain knowledge map with concept tree and coverage heatmap."""

    notes_text = ""
    for note in notes:
        notes_text += f"- [{note.get('title', '')}] (difficulty: {note.get('difficulty', '?')}, digest: L{note.get('digest_level', 0)})\n"

    concepts_text = ""
    for concept in concepts:
        concepts_text += f"- {concept.get('name', '')}: {concept.get('description', '')[:200]}\n"

    prompt = f"""Domain: {domain}

Notes in this domain:
{notes_text}

Concepts:
{concepts_text}

Generate a knowledge map as JSON:
{{
  "concept_tree": {{
    "root": "concept name",
    "children": [...nested up to 3 levels...]
  }},
  "coverage_heatmap": {{
    "subdomain_name": {{"mastered": 3, "total": 10, "percentage": 30}},
    ...
  }},
  "learning_path": [
    {{"step": 1, "topic": "...", "reason": "..."}},
    ...
  ],
  "knowledge_gaps": [
    {{"topic": "...", "importance": "high/medium/low", "recommended_resource": "..."}},
    ...
  ]
}}
"""

    response = await client.chat.completions.create(
        model=settings.AI_CHAT_MODEL,
        messages=[
            {"role": "system", "content": "You are a knowledge architect. Output valid JSON."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=4096,
        response_format={"type": "json_object"},
    )

    return json.loads(response.choices[0].message.content)
