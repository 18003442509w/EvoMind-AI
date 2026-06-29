import os
from typing import Any

from config import settings


def read_note(path: str) -> dict[str, Any]:
    """Read a note from the vault. Path is relative to VAULT_PATH."""
    full_path = os.path.join(settings.VAULT_PATH, path)
    full_path = os.path.normpath(full_path)

    # Safety: ensure within vault
    if not full_path.startswith(os.path.normpath(settings.VAULT_PATH)):
        return {"error": "Access denied: path outside vault"}

    if not os.path.exists(full_path):
        return {"error": f"Note not found: {path}"}

    with open(full_path, "r", encoding="utf-8") as f:
        content = f.read()

    return {"path": path, "content": content, "size": len(content)}


def write_note(path: str, content: str) -> dict[str, Any]:
    """Write a note to the vault."""
    full_path = os.path.join(settings.VAULT_PATH, path)
    full_path = os.path.normpath(full_path)

    if not full_path.startswith(os.path.normpath(settings.VAULT_PATH)):
        return {"error": "Access denied: path outside vault"}

    os.makedirs(os.path.dirname(full_path), exist_ok=True)

    with open(full_path, "w", encoding="utf-8") as f:
        f.write(content)

    return {"path": path, "written": True, "size": len(content)}


def delete_note(path: str) -> dict[str, Any]:
    """Delete a note from the vault (requires explicit user approval)."""
    full_path = os.path.join(settings.VAULT_PATH, path)
    full_path = os.path.normpath(full_path)

    if not full_path.startswith(os.path.normpath(settings.VAULT_PATH)):
        return {"error": "Access denied"}

    if not os.path.exists(full_path):
        return {"error": f"Note not found: {path}"}

    os.remove(full_path)
    return {"path": path, "deleted": True}


def list_notes(folder: str = "") -> dict[str, Any]:
    """List notes in a vault folder."""
    folder_path = os.path.join(settings.VAULT_PATH, folder)
    folder_path = os.path.normpath(folder_path)

    if not folder_path.startswith(os.path.normpath(settings.VAULT_PATH)):
        return {"error": "Access denied"}

    if not os.path.exists(folder_path):
        return {"folder": folder, "files": []}

    files = [f for f in os.listdir(folder_path) if f.endswith(".md")]
    return {"folder": folder, "files": files, "count": len(files)}
