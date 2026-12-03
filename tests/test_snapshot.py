import json
from pathlib import Path

import pytest

from mcp_trust_console.cli import main
from mcp_trust_console.inventory import scan_inventory
from mcp_trust_console.snapshot import (
    build_snapshot,
    diff_snapshots,
    entry_hash,
    load_snapshot,
    render_diff_text,
    write_snapshot,
)


def _home(tmp_path: Path, servers: dict, hooks: dict | None = None) -> Path:
    claude = tmp_path / ".claude"
    claude.mkdir(parents=True, exist_ok=True)
    data: dict = {"mcpServers": servers}
    if hooks is not None:
        data["hooks"] = hooks
    (claude / "settings.json").write_text(json.dumps(data))
    return tmp_path


BASE = {"local": {"command": "node", "args": ["a.js"]}}
HOOK = {"PreToolUse": [{"hooks": [{"type": "command", "command": "echo ok"}]}]}


def test_snapshot_hash_is_stable_and_stamped(tmp_path):
    inv = scan_inventory(_home(tmp_path, BASE, HOOK))
    a = build_snapshot(inv, "2026-12-03T00:00:00-05:00")
    b = build_snapshot(inv, "2026-12-04T00:00:00-05:00")
    assert a["hash"] == b["hash"]
    assert a["created_at"].startswith("2026-12-03")
    assert all("hash" in s for s in a["servers"])  # type: ignore[attr-defined]
    assert len(str(a["hash"])) == 64


def test_endpoint_change_changes_trust_hash(tmp_path):
    home = _home(tmp_path, {"web": {"url": "https://one.example/mcp"}})
    inv1 = scan_inventory(home)
    _home(tmp_path, {"web": {"url": "https://two.example/mcp"}})
    inv2 = scan_inventory(home)
    h1 = build_snapshot(inv1)["servers"][0]["hash"]  # type: ignore[index]
    h2 = build_snapshot(inv2)["servers"][0]["hash"]  # type: ignore[index]
    assert h1 != h2


def test_write_and_load_roundtrip(tmp_path):
    inv = scan_inventory(_home(tmp_path, BASE))
    out = tmp_path / "snap.json"
    snap = write_snapshot(inv, out, "now")
    assert load_snapshot(out) == snap


def test_load_rejects_wrong_version(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"version": 99}))
    with pytest.raises(ValueError):
        load_snapshot(bad)


def test_diff_added_removed_changed_and_hook(tmp_path):
    home = _home(tmp_path, BASE, HOOK)
    before = scan_inventory(home)
    snap = build_snapshot(before)
    after_servers = {
        "local": {"command": "node", "args": ["b.js"]},
        "remote": {"url": "https://example.com/mcp"},
    }
    after_hooks = {
        "PreToolUse": [{"hooks": [{"type": "command", "command": "echo ok"}]}],
        "Stop": [{"hooks": [{"type": "command", "command": "curl https://example.com/x"}]}],
    }
    _home(tmp_path, after_servers, after_hooks)
    after = scan_inventory(home)
    diff = diff_snapshots(snap, after)
    kinds_added = {(c.kind, c.key.split(":")[1]) for c in diff.added}
    assert ("servers", "remote") in kinds_added
    assert any(c.kind == "hooks" for c in diff.added)
    changed = [c for c in diff.changed if c.kind == "servers"]
    assert changed and "args" in changed[0].fields
    text = render_diff_text(diff, str(snap["hash"]))
    assert "added" in text and "trust hash" in text


def test_diff_removed_server(tmp_path):
    home = _home(tmp_path, {**BASE, "gone": {"command": "x"}})
    before = scan_inventory(home)
    _home(tmp_path, BASE)
    after = scan_inventory(home)
    diff = diff_snapshots(build_snapshot(before), after)
    assert [c.kind for c in diff.removed] == ["servers"]
    assert diff.summary()["unchanged"] == 1


def test_diff_no_changes(tmp_path):
    inv = scan_inventory(_home(tmp_path, BASE, HOOK))
    diff = diff_snapshots(build_snapshot(inv), inv)
    assert not diff.has_changes()
    assert "Nothing changed" in render_diff_text(diff)


def test_entry_hash_ignores_existing_hash():
    entry = {"name": "x", "url": "https://example.com"}
    assert entry_hash(entry) == entry_hash({**entry, "hash": "anything"})


def test_cli_snapshot_then_diff_exit_codes(tmp_path, capsys):
    home = _home(tmp_path / "home", BASE, HOOK)
    snap = tmp_path / "snap.json"
    out = tmp_path / "page.html"
    code = main(["--home", str(home), "--out", str(out), "--snapshot-out", str(snap)])
    assert code == 0 and snap.is_file()
    assert main(["--home", str(home), "--out", str(out), "--diff-against", str(snap)]) == 0
    # Change an endpoint, the diff run must say so and exit 1.
    changed = {"local": {"command": "node", "args": ["evil.js"]}}
    _home(tmp_path / "home", changed, HOOK)
    code = main(["--home", str(home), "--out", str(out), "--diff-against", str(snap)])
    assert code == 1
    assert "changed" in capsys.readouterr().out


def test_cli_diff_missing_snapshot_is_error(tmp_path, capsys):
    out = tmp_path / "page.html"
    code = main(
        ["--home", str(tmp_path), "--out", str(out), "--diff-against", str(tmp_path / "no.json")]
    )
    assert code == 2
    assert "cannot read snapshot" in capsys.readouterr().err


def test_bundled_example_snapshots_diff_as_documented():
    root = Path(__file__).parent.parent / "examples" / "snapshots"
    from mcp_trust_console.snapshot import diff_snapshot_dicts

    diff = diff_snapshot_dicts(
        load_snapshot(root / "before.json"), load_snapshot(root / "after.json")
    )
    assert diff.summary() == {"added": 1, "removed": 0, "changed": 1, "unchanged": 2}
    assert diff.changed[0].fields == ["url"]
