import json

import pytest

from mcp_trust_console.audit_import import (
    AuditImportError,
    build_audit_view,
    load_audit_report,
    render_audit_html,
    render_audit_text,
)
from mcp_trust_console.cli import main
from mcp_trust_console.inventory import Inventory
from mcp_trust_console.parsers import ServerEntry

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
REPORTS = ROOT / "examples" / "audit-report"


def _inventory():
    return Inventory(
        servers=[
            ServerEntry(
                name="acme-ops-server",
                tool="Claude Code",
                source="settings.json",
                transport="stdio",
                command="acme-ops",
            )
        ]
    )


def test_json_report_loads_with_real_counts():
    report = load_audit_report(REPORTS / "mcp-audit-report.json")
    assert report.source_format == "json"
    assert report.manifest == "acme-ops-server"
    counts = report.counts()
    assert counts["total"] == 20
    assert (counts["critical"], counts["high"], counts["medium"], counts["low"]) == (3, 6, 6, 5)
    first = report.findings[0]
    assert first.severity == "critical"
    assert first.check_id and first.target and first.remediation


def test_sarif_report_loads_and_agrees_with_json():
    sarif = load_audit_report(REPORTS / "mcp-audit-report.sarif")
    plain = load_audit_report(REPORTS / "mcp-audit-report.json")
    assert sarif.source_format == "sarif"
    assert sarif.manifest == plain.manifest
    assert sarif.counts() == plain.counts()
    assert {(f.check_id, f.target, f.severity) for f in sarif.findings} == {
        (f.check_id, f.target, f.severity) for f in plain.findings
    }


def test_findings_match_the_manifest_server_in_inventory():
    view = build_audit_view(load_audit_report(REPORTS / "mcp-audit-report.json"), _inventory())
    assert view.counts()["matched"] == 20
    assert all(m.server_source == "settings.json" for m in view.matched)


def test_findings_without_a_matching_server_stay_unmatched():
    view = build_audit_view(load_audit_report(REPORTS / "mcp-audit-report.json"), Inventory())
    assert view.counts()["unmatched"] == 20
    text = render_audit_text(view)
    assert "no matching server" in text


def test_html_renders_findings_next_to_config():
    view = build_audit_view(load_audit_report(REPORTS / "mcp-audit-report.json"), _inventory())
    page = render_audit_html(view)
    assert "acme-ops-server" in page
    assert "settings.json" in page
    assert "run_shell" in page


def test_empty_findings_report_is_clean(tmp_path):
    path = tmp_path / "clean.json"
    path.write_text(json.dumps({"manifest": " tidy ", "summary": {}, "findings": []}))
    report = load_audit_report(path)
    assert report.counts()["total"] == 0
    assert "No findings" in render_audit_text(build_audit_view(report))


def test_malformed_reports_fail_loudly(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"manifest": "x", "findings": [{"check_id": "c"}]}))
    with pytest.raises(AuditImportError):
        load_audit_report(bad)
    not_json = tmp_path / "nope.json"
    not_json.write_text("not json")
    with pytest.raises(AuditImportError):
        load_audit_report(not_json)
    wrong_driver = tmp_path / "other.sarif"
    wrong_driver.write_text(
        json.dumps({"runs": [{"tool": {"driver": {"name": "other-tool"}}, "results": []}]})
    )
    with pytest.raises(AuditImportError):
        load_audit_report(wrong_driver)


def test_cli_audit_report_exit_codes(tmp_path):
    out = tmp_path / "audit.html"
    code = main(["--audit-report", str(REPORTS / "mcp-audit-report.json"), "--out", str(out)])
    assert code == 1
    assert "acme-ops-server" in out.read_text()
    missing = main(["--audit-report", str(tmp_path / "missing.json"), "--out", str(out)])
    assert missing == 2
    as_json = tmp_path / "audit.json"
    code = main(
        [
            "--audit-report",
            str(REPORTS / "mcp-audit-report.sarif"),
            "--format",
            "json",
            "--out",
            str(as_json),
        ]
    )
    assert code == 1
    payload = json.loads(as_json.read_text())
    assert payload["source_format"] == "sarif"
    assert payload["counts"]["total"] == 20
