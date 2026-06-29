import os
from dataclasses import dataclass
from typing import Any

import yaml

from config import settings


@dataclass
class ConstraintResult:
    passed: bool
    violations: list[str]
    warnings: list[str]


class HarnessEngine:
    """Central constraint engine that enforces learning and code quality rules."""

    def __init__(self):
        self.config = self._load_config()

    def _load_config(self) -> dict:
        config_path = os.path.join(settings.CONFIG_PATH, "harness.yaml")
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        return {}

    def check_daily_intake_limit(self, today_count: int) -> ConstraintResult:
        """Check if daily intake limit is exceeded."""
        limit = self.config.get("workflow_guard", {}).get("max_daily_intake", 5)
        if today_count >= limit:
            return ConstraintResult(
                passed=False,
                violations=[f"每日摄入已达上限 ({limit}篇)，请先消化已有知识"],
                warnings=[],
            )
        return ConstraintResult(passed=True, violations=[], warnings=[])

    def check_digest_requirement(self, undigested_count: int) -> ConstraintResult:
        """Check if minimum digestion requirement is met before new intake."""
        required = self.config.get("workflow_guard", {}).get("min_digest_before_intake", 2)
        if undigested_count >= required:
            return ConstraintResult(
                passed=False,
                violations=[f"有 {undigested_count} 篇未消化笔记，需至少消化 {required} 篇后才能继续摄入"],
                warnings=[],
            )
        return ConstraintResult(passed=True, violations=[], warnings=[])

    def check_note_frontmatter(self, content: str) -> ConstraintResult:
        """Verify note has required frontmatter."""
        violations = []
        required_fields = ["title", "tags", "status", "source", "difficulty", "confidence"]

        if not content.startswith("---"):
            return ConstraintResult(passed=False, violations=["Missing frontmatter block (---)"], warnings=[])

        # Extract frontmatter between --- markers
        parts = content.split("---", 2)
        if len(parts) < 3:
            return ConstraintResult(passed=False, violations=["Malformed frontmatter"], warnings=[])

        frontmatter = parts[1]

        for field in required_fields:
            if field not in frontmatter:
                violations.append(f"Missing required field: {field}")

        return ConstraintResult(
            passed=len(violations) == 0,
            violations=violations,
            warnings=[],
        )

    def check_no_fabrication(self, ai_content: str, source_text: str) -> ConstraintResult:
        """Check if AI-generated content contains unsupported claims (heuristic)."""
        warnings = []

        if "⚠️" not in ai_content:
            warnings.append("No speculation markers found — AI may present uncertain claims as fact")

        if "综上所述" in ai_content and len(source_text) < 200:
            warnings.append("Long conclusion from short source — possible hallucination")

        return ConstraintResult(passed=True, violations=[], warnings=warnings)

    def check_stale_notes(self, days_without_review: int) -> ConstraintResult:
        """Check if notes are past review deadline."""
        warning_days = self.config.get("workflow_guard", {}).get("review_reminder_days", 3)
        stale_days = self.config.get("workflow_guard", {}).get("stale_mark_days", 30)

        warnings = []
        violations = []

        if days_without_review >= stale_days:
            violations.append(f"笔记 {days_without_review} 天未复习，已标记为'可能遗忘'")
        elif days_without_review >= warning_days:
            warnings.append(f"笔记已 {days_without_review} 天未复习，建议今日复习")

        return ConstraintResult(passed=len(violations) == 0, violations=violations, warnings=warnings)

    def check_code_changes(self, diff_content: str) -> ConstraintResult:
        """Check code changes against quality rules."""
        violations = []
        warnings = []

        if "TODO" in diff_content or "FIXME" in diff_content:
            violations.append("Contains TODO/FIXME — resolve before committing")

        # Simple function length heuristic
        added_lines = [l for l in diff_content.split("\n") if l.startswith("+")]
        if len(added_lines) > 50 and "def " in diff_content:
            warnings.append("Adding 50+ lines — consider splitting into smaller functions")

        return ConstraintResult(passed=len(violations) == 0, violations=violations, warnings=warnings)
