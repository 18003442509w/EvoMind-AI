import json
import os
from datetime import date, timedelta

from openai import AsyncOpenAI

from config import settings

client = AsyncOpenAI(
    api_key=settings.DEEPSEEK_API_KEY,
    base_url=settings.DEEPSEEK_BASE_URL,
)

WEEKLY_PROMPT = """You are a knowledge synthesizer writing in the style of Andrej Karpathy's blog posts. Given the learner's notes from this week, generate a structured weekly learning summary.

Output as JSON:
{
  "insights": ["key insight 1 in Chinese", "key insight 2", ...],  // 3-5 items
  "concept_graph_mermaid": "mermaid diagram code showing concept relationships",
  "recommended_reading": ["title 1 — why", "title 2 — why"],  // 3-5 items
  "learned_section": "A first-person narrative: 'This week I learned...' in Karpathy's reflective, humble style. ~300 words in Chinese.",
  "still_confused": "What the learner is still struggling with, humbly acknowledged"
}
"""


async def generate_weekly_digest(notes_content: list[dict]) -> dict:
    """Generate a weekly learning summary from recent notes."""

    notes_text = ""
    for note in notes_content:
        notes_text += f"\n### {note.get('title', '')}\n{note.get('content', '')[:1000]}\n"

    if not notes_text.strip():
        return {
            "insights": ["本周暂无新笔记"],
            "concept_graph_mermaid": "graph LR\n    A[No new notes]",
            "recommended_reading": [],
            "learned_section": "本周尚未添加新笔记。去读点什么吧！",
            "still_confused": "",
        }

    response = await client.chat.completions.create(
        model=settings.AI_CHAT_MODEL,
        messages=[
            {"role": "system", "content": "You are a precise knowledge synthesizer. Output valid JSON."},
            {"role": "user", "content": f"{WEEKLY_PROMPT}\n\nNotes from this week:\n{notes_text[:8000]}"},
        ],
        temperature=0.5,
        max_tokens=4096,
        response_format={"type": "json_object"},
    )

    result = json.loads(response.choices[0].message.content)

    # Write to vault
    today = date.today()
    week_num = today.isocalendar()[1]
    week_file = f"weekly/{today.year}-W{week_num:02d}.md"

    markdown = _build_weekly_markdown(week_num, result)
    filepath = os.path.join(settings.VAULT_PATH, week_file)
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(markdown)

    return {
        **result,
        "week": f"{today.year}-W{week_num:02d}",
        "raw_markdown": markdown,
        "file_path": filepath,
    }


def _build_weekly_markdown(week_num: int, data: dict) -> str:
    insights = "\n".join(f"- {i}" for i in data.get("insights", []))
    reading = "\n".join(f"- {r}" for r in data.get("recommended_reading", []))

    return f"""---
week: {week_num}
year: {date.today().year}
generated: {date.today().isoformat()}
tags: [weekly-digest]
---

# Week {week_num} 学习摘要

## 🔑 核心发现

{insights}

## 🗺️ 概念关系图

```mermaid
{data.get('concept_graph_mermaid', '')}
```

## 📝 我学到了什么

{data.get('learned_section', '')}

## ❓ 我还在困惑

{data.get('still_confused', '')}

## 📚 推荐阅读

{reading}

---
*由 Synapse AI 自动生成 — 稍作修改即可发布*
"""
