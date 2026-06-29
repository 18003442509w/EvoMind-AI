import json
import os
from typing import Any

import yaml

from config import settings

_registry: dict[str, dict] = {}
_enabled_servers: set[str] = set()


def load_mcp_registry():
    """Load MCP server definitions from config file."""
    global _registry

    config_path = os.path.join(settings.CONFIG_PATH, "mcp_servers.yaml")
    if not os.path.exists(config_path):
        return

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    _registry = {}
    for name, server_config in config.get("servers", {}).items():
        if server_config.get("enabled", False):
            _registry[name] = server_config
            _enabled_servers.add(name)


def get_enabled_servers() -> list[str]:
    return list(_enabled_servers)


def get_server_config(name: str) -> dict | None:
    return _registry.get(name)


def can_auto_approve(server_name: str, tool_name: str) -> bool:
    """Check if a tool can be auto-approved."""
    server = _registry.get(server_name)
    if not server:
        return False
    return tool_name in server.get("auto_approve", [])


def requires_approval(server_name: str, tool_name: str) -> bool:
    """Check if a tool requires user approval."""
    server = _registry.get(server_name)
    if not server:
        return True
    return tool_name in server.get("require_approval", [])


# Load on module import
load_mcp_registry()
