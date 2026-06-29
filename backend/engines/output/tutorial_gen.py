import json
import os

from openai import AsyncOpenAI

from config import settings

client = AsyncOpenAI(
    api_key=settings.DEEPSEEK_API_KEY,
    base_url=settings.DEEPSEEK_BASE_URL,
)

TUTORIAL_PROMPT = """Generate a tutorial in Karpathy's teaching style for the given concept. Output as JSON:

{
  "title": "From Scratch: Implementing [Concept]",
  "introduction": "Motivational intro, why understanding this from scratch matters",
  "theory_sections": [
    {"heading": "...", "content": "Step-by-step derivation in markdown with LaTeX formulas"}
  ],
  "code_sections": [
    {"heading": "...", "code": "Python code (well-commented)", "explanation": "What the code does and why"}
  ],
  "visualization_hint": "What to visualize to deepen understanding",
  "conclusion": "What you should now understand, and where to go next"
}
"""


async def generate_tutorial(note_slug: str, note_content: str, title: str) -> dict:
    """Generate a Jupyter-notebook-style tutorial from a digested concept."""

    response = await client.chat.completions.create(
        model=settings.AI_CHAT_MODEL,
        messages=[
            {"role": "system", "content": "You are a master educator who writes Karpathy-style tutorials. Output valid JSON."},
            {"role": "user", "content": f"{TUTORIAL_PROMPT}\n\nConcept: {title}\n\nSource notes:\n{note_content[:6000]}"},
        ],
        temperature=0.4,
        max_tokens=8192,
        response_format={"type": "json_object"},
    )

    result = json.loads(response.choices[0].message.content)

    # Write to vault
    project_dir = os.path.join(settings.VAULT_PATH, "projects", note_slug)
    os.makedirs(project_dir, exist_ok=True)

    tutorial_md = _build_tutorial_markdown(result)
    filepath = os.path.join(project_dir, "tutorial.md")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(tutorial_md)

    result["file_path"] = filepath
    return result


def _build_tutorial_markdown(data: dict) -> str:
    md = f"""# {data.get('title', 'Tutorial')}

## 引言

{data.get('introduction', '')}

"""
    for section in data.get("theory_sections", []):
        md += f"\n## {section['heading']}\n\n{section['content']}\n"

    md += "\n## 代码实现\n"
    for section in data.get("code_sections", []):
        md += f"\n### {section['heading']}\n\n```python\n{section['code']}\n```\n\n{section['explanation']}\n"

    md += f"""

## 可视化建议

{data.get('visualization_hint', '')}

## 总结

{data.get('conclusion', '')}
"""
    return md
