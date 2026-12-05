import hashlib
import json
from pathlib import Path

from mcp_trust_console import hook_content_hash, run_checks, scan_inventory
from mcp_trust_console.checks import render_checks_text
from mcp_trust_console.cli import main
from mcp_trust_console.inventory import Inventory
from mcp_trust_console.parsers import HookEntry, TrustRecord

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "examples" / "sample-configs"


def _home(tmp_path: Path, sample: str) -> Path:
    cfg = tmp_path / ".claude"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "settings.json").write_text((SAMPLES / sample).read_text(encoding="utf-8"))
    return tmp_path


def _checks(inv) -> set[str]:
    return {f.check for f in run_checks(inv).findings}


def test_clean_fixture_has_no_flags(tmp_path):
    inv = scan_inventory(_home(tmp_path, "clean-settings.json"))
    report = run_checks(inv)
    assert report.findings == []
    assert "No remote endpoints" in render_checks_text(report)


def test_injected_fixture_flags_every_check(tmp_path):
    inv = scan_inventory(_home(tmp_path, "injected-settings.json"))
    assert _checks(inv) == {
        "remote_endpoint",
        "insecure_remote_endpoint",
        "auto_approved_hook",
        "hook_remote_fetch",
        "trust_hash_mismatch",
        "trust_hash_orphan",
    }


def test_findings_cite_the_config_line(tmp_path):
    inv = scan_inventory(_home(tmp_path, "injected-settings.json"))
    report = run_checks(inv)
    remote = next(f for f in report.findings if f.check == "remote_endpoint")
    assert remote.line > 0
    assert "remote-docs" in remote.line_text or "example.com" in remote.line_text
    assert remote.citation().endswith(f":{remote.line}")
    assert remote.risk.endswith(".")
    mismatch = next(f for f in report.findings if f.check == "trust_hash_mismatch")
    assert mismatch.severity == "critical"
    assert mismatch.line > 0


def test_localhost_server_is_not_remote(tmp_path):
    cfg = tmp_path / ".claude"
    cfg.mkdir(parents=True)
    (cfg / "settings.json").write_text(
        json.dumps({"mcpServers": {"local": {"url": "http://localhost:9000/mcp"}}})
    )
    assert _checks(scan_inventory(tmp_path)) == set()


def test_matching_trust_hash_is_quiet():
    hook = HookEntry(
        name="command", tool="Claude Code", source="s.json", event="PreToolUse", command="echo ok"
    )
    inv = Inventory(
        hooks=[hook],
        trust_records=[
            TrustRecord(
                subject="PreToolUse hook",
                tool="Claude Code",
                source="s.json",
                declared_hash=hook_content_hash(hook),
                event="PreToolUse",
                command="echo ok",
            )
        ],
    )
    assert _checks(inv) == set()


def test_command_only_trust_hash_also_matches():
    hook = HookEntry(
        name="command", tool="Claude Code", source="s.json", event="Stop", command="echo done"
    )
    inv = Inventory(
        hooks=[hook],
        trust_records=[
            TrustRecord(
                subject="Stop hook",
                tool="Claude Code",
                source="s.json",
                declared_hash=hashlib.sha256(b"echo done").hexdigest(),
                event="Stop",
                command="echo done",
            )
        ],
    )
    assert "trust_hash_mismatch" not in _checks(inv)


def test_cli_checks_exit_codes(tmp_path, capsys):
    clean = _home(tmp_path / "clean", "clean-settings.json")
    out = tmp_path / "page.html"
    assert main(["--home", str(clean), "--out", str(out), "--checks"]) == 0
    injected = _home(tmp_path / "bad", "injected-settings.json")
    assert main(["--home", str(injected), "--out", str(out), "--checks"]) == 1
    text = capsys.readouterr().out
    assert "trust_hash_mismatch" in text
    assert "remote_endpoint" in text


def test_json_report_includes_checks(tmp_path):
    home = _home(tmp_path, "injected-settings.json")
    out = tmp_path / "report.json"
    assert main(["--home", str(home), "--out", str(out), "--format", "json"]) == 0
    data = json.loads(out.read_text())
    assert data["checks"]["summary"]["total"] == 6
    assert data["checks"]["findings"][0]["citation"]


def test_html_page_has_trust_checks_section(tmp_path):
    home = _home(tmp_path, "injected-settings.json")
    out = tmp_path / "page.html"
    assert main(["--home", str(home), "--out", str(out)]) == 0
    page = out.read_text()
    assert "Trust checks" in page
    assert "trust_hash_mismatch" in page
