"""Walk the known locations and build one inventory.

Read-only by construction: this module opens files for reading and
lists skill directories. It never writes to a config location and
never makes a network call.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from mcp_trust_console.locations import LOCATIONS
from mcp_trust_console.parsers import (
    HookEntry,
    ServerEntry,
    SkillEntry,
    TrustRecord,
    parse_json_config,
    parse_skill_file,
    parse_toml_config,
)


@dataclass
class Inventory:
    servers: list[ServerEntry] = field(default_factory=list)
    hooks: list[HookEntry] = field(default_factory=list)
    skills: list[SkillEntry] = field(default_factory=list)
    trust_records: list[TrustRecord] = field(default_factory=list)
    files_found: list[str] = field(default_factory=list)
    files_missing: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def summary(self) -> dict[str, int]:
        return {
            "servers": len(self.servers),
            "hooks": len(self.hooks),
            "skills": len(self.skills),
            "files_found": len(self.files_found),
            "files_missing": len(self.files_missing),
            "errors": len(self.errors),
            "trust_records": len(self.trust_records),
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "summary": self.summary(),
            "servers": [vars(s) | {"args": list(s.args)} for s in self.servers],
            "hooks": [vars(h) for h in self.hooks],
            "skills": [vars(s) for s in self.skills],
            "trust_records": [vars(r) for r in self.trust_records],
            "files_found": list(self.files_found),
            "files_missing": list(self.files_missing),
            "errors": list(self.errors),
        }


def scan_inventory(home: Path, project: Path | None = None) -> Inventory:
    inv = Inventory()
    seen: set[Path] = set()
    for loc in LOCATIONS:
        base = project if (loc.scope == "project" and project is not None) else home
        if loc.scope == "project" and project is None:
            continue
        path = base / loc.relative
        if path in seen:
            continue
        seen.add(path)
        if loc.kind == "skills":
            if not path.is_dir():
                inv.files_missing.append(str(path))
                continue
            inv.files_found.append(str(path))
            for skill_file in sorted(path.glob("*/SKILL.md")) + sorted(path.glob("*/skill.md")):
                inv.skills.append(parse_skill_file(skill_file, loc.tool))
            continue
        if not path.is_file():
            inv.files_missing.append(str(path))
            continue
        inv.files_found.append(str(path))
        text = path.read_text(encoding="utf-8", errors="replace")
        parsed = (
            parse_toml_config(text, loc.tool, str(path))
            if loc.kind == "toml"
            else parse_json_config(text, loc.tool, str(path))
        )
        inv.servers.extend(parsed.servers)
        inv.hooks.extend(parsed.hooks)
        inv.trust_records.extend(parsed.trust_records)
        inv.errors.extend(parsed.errors)
    inv.servers.sort(key=lambda s: (s.tool, s.name))
    inv.hooks.sort(key=lambda h: (h.tool, h.event, h.command))
    inv.skills.sort(key=lambda s: (s.tool, s.name))
    inv.trust_records.sort(key=lambda r: (r.tool, r.subject))
    return inv
