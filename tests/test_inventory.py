import json
from pathlib import Path

from mcp_trust_console.inventory import scan_inventory


def _home(tmp_path: Path) -> Path:
    claude = tmp_path / ".claude"
    claude.mkdir()
    (claude / "settings.json").write_text(
        json.dumps(
            {
                "mcpServers": {"local": {"command": "node", "args": ["a.js"]}},
            }
        )
    )
    skills = claude / "skills" / "reviewer"
    skills.mkdir(parents=True)
    (skills / "SKILL.md").write_text(
        "---\nname: reviewer\ndescription: Reviews code.\n---\nBody.\n"
    )
    cursor = tmp_path / ".cursor"
    cursor.mkdir()
    (cursor / "mcp.json").write_text(
        json.dumps(
            {
                "mcpServers": {"web": {"url": "https://example.com/mcp"}},
            }
        )
    )
    return tmp_path


def test_scan_finds_servers_and_skills(tmp_path):
    inv = scan_inventory(_home(tmp_path))
    assert inv.summary()["servers"] == 2
    assert inv.summary()["skills"] == 1
    assert inv.skills[0].name == "reviewer"
    assert inv.errors == []


def test_scan_missing_files_are_reported_not_errors(tmp_path):
    inv = scan_inventory(tmp_path)
    assert inv.summary()["servers"] == 0
    assert inv.summary()["files_missing"] >= 1
    assert inv.errors == []


def test_scan_is_read_only(tmp_path):
    home = _home(tmp_path)
    before = sorted(str(p) for p in home.rglob("*"))
    scan_inventory(home)
    after = sorted(str(p) for p in home.rglob("*"))
    assert before == after
