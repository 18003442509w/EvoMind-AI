import os
import uuid
from datetime import date

from config import settings


def record_thought(
    note_slug: str,
    question: str,
    answer: str,
    level: int,
    evaluation: str,
) -> str:
    """Append a thought log entry to the note file in the Obsidian vault."""
    vault_path = settings.VAULT_PATH

    # Find the note file
    note_path = _find_note_file(vault_path, note_slug)
    if not note_path:
        return ""

    timestamp = date.today().isoformat()
    thought_entry = f"""

---

### 🧠 问答 (级别 {level}) — {timestamp}

**问：** {question}

**答：** {answer}

**AI 评价：** {evaluation}
"""

    with open(note_path, "a", encoding="utf-8") as f:
        f.write(thought_entry)

    return note_path


def record_code_experiment(
    note_slug: str,
    code: str,
    language: str = "python",
) -> str:
    """Write a code experiment to the projects directory."""
    project_dir = os.path.join(settings.VAULT_PATH, "projects", note_slug)
    os.makedirs(project_dir, exist_ok=True)

    ext_map = {"python": ".py", "javascript": ".js", "rust": ".rs"}
    ext = ext_map.get(language, ".py")

    filename = f"experiment_{uuid.uuid4().hex[:8]}{ext}"
    filepath = os.path.join(project_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(code)

    return filepath


def _find_note_file(vault_path: str, slug: str) -> str | None:
    """Search vault recursively for a note file matching the slug."""
    for root, _, files in os.walk(vault_path):
        for filename in files:
            if filename.endswith(".md") and slug in filename:
                return os.path.join(root, filename)
    return None
