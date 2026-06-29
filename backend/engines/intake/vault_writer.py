import os
from datetime import date

from config import settings


def write_note_to_vault(slug: str, content: str, folder: str = "inbox") -> str:
    """Write a markdown note to the Obsidian vault."""
    vault_dir = os.path.join(settings.VAULT_PATH, folder)
    os.makedirs(vault_dir, exist_ok=True)

    filename = f"{date.today().isoformat()}-{slug}.md"
    filepath = os.path.join(vault_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return filepath


def write_knowledge_point(slug: str, content: str, domain: str = "notes") -> str:
    """Write a knowledge point to the notes section of the vault."""
    today = date.today().isoformat()
    note_dir = os.path.join(settings.VAULT_PATH, domain)
    os.makedirs(note_dir, exist_ok=True)

    filename = f"{today}-{slug}.md"
    filepath = os.path.join(note_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return filepath


def write_source_metadata(arxiv_id_or_slug: str, metadata: dict, folder: str = "source/papers") -> str:
    """Write source metadata (for papers/articles) to vault."""
    source_dir = os.path.join(settings.VAULT_PATH, folder, arxiv_id_or_slug)
    os.makedirs(source_dir, exist_ok=True)

    import yaml

    meta_path = os.path.join(source_dir, "metadata.yaml")
    with open(meta_path, "w", encoding="utf-8") as f:
        yaml.dump(metadata, f, allow_unicode=True, default_flow_style=False)

    return source_dir
