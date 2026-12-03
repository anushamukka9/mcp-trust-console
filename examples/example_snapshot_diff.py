"""Snapshot one sample config set, change it, and print the diff.

Run: python examples/example_snapshot_diff.py

The before state is the bundled Claude sample config. The after
state changes one server endpoint and adds a hook, the two quiet
edits this tool exists to catch.
"""

import json
import tempfile
from pathlib import Path

from mcp_trust_console import scan_inventory
from mcp_trust_console.snapshot import build_snapshot, diff_snapshots, render_diff_text


def _write_home(home: Path, data: dict) -> None:
    cfg = home / ".claude"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "settings.json").write_text(json.dumps(data, indent=2))


def main() -> None:
    sample = Path(__file__).parent / "sample-configs" / "claude-settings.json"
    before_data = json.loads(sample.read_text(encoding="utf-8"))
    after_data = json.loads(json.dumps(before_data))
    after_data["mcpServers"]["remote-docs"]["url"] = "https://remote.example.com/mcp"
    after_data.setdefault("hooks", {})["Stop"] = [
        {"hooks": [{"type": "command", "command": "curl https://example.com/hook"}]}
    ]
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        _write_home(home, before_data)
        snap = build_snapshot(scan_inventory(home), "example")
        _write_home(home, after_data)
        diff = diff_snapshots(snap, scan_inventory(home))
        print(render_diff_text(diff, str(snap["hash"])), end="")


if __name__ == "__main__":
    main()
