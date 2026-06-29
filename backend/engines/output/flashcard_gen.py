import json
import os

from openai import AsyncOpenAI

from config import settings

client = AsyncOpenAI(
    api_key=settings.DEEPSEEK_API_KEY,
    base_url=settings.DEEPSEEK_BASE_URL,
)


async def generate_flashcards(note_slug: str, content: str, title: str, num_cards: int = 10) -> list[dict]:
    """Generate Anki-compatible flashcards from a note."""

    prompt = f"""Extract the {num_cards} most important concepts from this note and create flashcards.
Output as JSON array:
[
  {{
    "front": "Question or prompt (in Chinese)",
    "back": "Answer or explanation (in Chinese, markdown allowed)",
    "tags": ["tag1", "tag2"],
    "difficulty": 1-3
  }}
]
"""

    response = await client.chat.completions.create(
        model=settings.AI_CHAT_MODEL,
        messages=[
            {"role": "system", "content": "You are a flashcard generator. Output valid JSON."},
            {"role": "user", "content": f"{prompt}\n\nNote: {title}\n\n{content[:5000]}"},
        ],
        temperature=0.3,
        max_tokens=4096,
        response_format={"type": "json_object"},
    )

    # The model may return {"flashcards": [...]} or just [...]
    raw = json.loads(response.choices[0].message.content)
    cards = raw if isinstance(raw, list) else raw.get("flashcards", raw.get("cards", []))

    # Write to vault in CSV format (Anki import compatible)
    flashcard_dir = os.path.join(settings.VAULT_PATH, "flashcards")
    os.makedirs(flashcard_dir, exist_ok=True)

    csv_lines = ["Front,Back,Tags"]
    for card in cards:
        front = card["front"].replace('"', '""')
        back = card["back"].replace('"', '""')
        tags = " ".join(card.get("tags", []))
        csv_lines.append(f'"{front}","{back}","{tags}"')

    filepath = os.path.join(flashcard_dir, f"{note_slug}-cards.csv")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(csv_lines))

    return cards
