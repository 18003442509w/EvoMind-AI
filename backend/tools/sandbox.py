import os
import re
import time
from dataclasses import dataclass
from typing import Any


@dataclass
class ToolResult:
    success: bool
    data: Any
    error: str | None = None
    requires_approval: bool = False
    audit_log: str = ""


# Domain whitelist for URL fetching
DOMAIN_WHITELIST = [
    r".*\.arxiv\.org$",
    r".*\.github\.com$",
    r".*\.wikipedia\.org$",
    r".*\.scholar\.google\.com$",
    r".*\.openreview\.net$",
    r".*\.semanticscholar\.org$",
    r".*\.acm\.org$",
    r".*\.ieee\.org$",
    r".*\.paperswithcode\.com$",
]


def check_url_whitelist(url: str) -> bool:
    """Check if URL is in the allowed domain whitelist."""
    from urllib.parse import urlparse

    hostname = urlparse(url).hostname
    if not hostname:
        return False

    for pattern in DOMAIN_WHITELIST:
        if re.match(pattern, hostname):
            return True

    return False


def sandbox_file_operation(operation: str, path: str) -> ToolResult:
    """Sandbox file operations to vault directory only."""
    vault = os.path.normpath(settings.VAULT_PATH)
    full_path = os.path.normpath(os.path.join(vault, path))

    if not full_path.startswith(vault):
        return ToolResult(
            success=False,
            data=None,
            error="Access denied: path outside vault",
            audit_log=f"BLOCKED: {operation} on {path} (outside vault)",
        )

    return ToolResult(success=True, data={"path": path, "operation": operation}, audit_log=f"ALLOWED: {operation} on {path}")


def sandbox_web_request(url: str) -> ToolResult:
    """Check web request against whitelist."""
    if not check_url_whitelist(url):
        return ToolResult(
            success=False,
            data=None,
            error=f"URL not in whitelist: {url}",
            audit_log=f"BLOCKED: web request to {url}",
            requires_approval=True,
        )

    return ToolResult(success=True, data={"url": url}, audit_log=f"ALLOWED: web request to {url}")


def sandbox_tool_execution(tool_name: str, params: dict) -> ToolResult:
    """General tool execution sandbox with timeout."""
    start = time.time()

    # Check MCP permissions
    from tools.mcp_registry import can_auto_approve, requires_approval

    server, func = tool_name.split(".", 1) if "." in tool_name else ("builtin", tool_name)

    if requires_approval(server, func):
        return ToolResult(
            success=False,
            data=None,
            error=None,
            requires_approval=True,
            audit_log=f"REQUIRES_APPROVAL: {tool_name}",
        )

    elapsed = time.time() - start
    if elapsed > 30:
        return ToolResult(
            success=False, data=None, error="Tool execution timeout (30s)", audit_log=f"TIMEOUT: {tool_name}"
        )

    return ToolResult(success=True, data={"tool": tool_name, "params": params}, audit_log=f"EXECUTED: {tool_name}")


# Lazy import for settings
from config import settings  # noqa: E402
