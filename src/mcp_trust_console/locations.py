"""Known config locations for the agent tools I check.

Paths are relative to a home directory, plus a few project-local ones.
Nothing here is assumed to exist. Missing files are normal and are
reported as not found, never as an error.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Location:
    tool: str
    kind: str  # "json" or "toml" or "skills"
    relative: str
    scope: str  # "user" or "project"


LOCATIONS: tuple[Location, ...] = (
    Location("Claude Code", "json", ".claude/settings.json", "user"),
    Location("Claude Code", "json", ".claude.json", "user"),
    Location("Claude Code", "json", ".claude/settings.json", "project"),
    Location("Claude Code", "skills", ".claude/skills", "user"),
    Location("Codex", "toml", ".codex/config.toml", "user"),
    Location("Codex", "skills", ".codex/skills", "user"),
    Location("Cursor", "json", ".cursor/mcp.json", "user"),
    Location("Cursor", "json", ".cursor/mcp.json", "project"),
    Location("Windsurf", "json", ".codeium/windsurf/mcp_config.json", "user"),
)
