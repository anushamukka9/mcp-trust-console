"""Open the bundled mcp-audit reports next to a matching inventory.

Run: python examples/example_audit_report.py

The story: mcp-audit audited a manifest called acme-ops-server
and found 20 problems, from a shell tool with no guardrails to
resources pointing at credential files. This example loads the
JSON report and the SARIF report mcp-audit wrote for that same
audit, checks they agree, and matches the findings to a small
inventory where acme-ops-server sits in a Claude Code settings
file. Every finding should land on that server and that file.

The sample reports in examples/audit-report/ are real mcp-audit
output on its own vulnerable example manifest. Nothing here
runs a server or changes a config.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mcp_trust_console.audit_import import build_audit_view, load_audit_report, render_audit_text
from mcp_trust_console.inventory import Inventory
from mcp_trust_console.parsers import ServerEntry

HERE = Path(__file__).resolve().parent / "audit-report"


def main() -> int:
    inventory = Inventory(
        servers=[
            ServerEntry(
                name="acme-ops-server",
                tool="Claude Code",
                source="~/.claude/settings.json",
                transport="stdio",
                command="acme-ops",
            ),
            ServerEntry(
                name="filesystem",
                tool="Claude Code",
                source="~/.claude/settings.json",
                transport="stdio",
                command="npx",
            ),
        ]
    )
    json_view = build_audit_view(load_audit_report(HERE / "mcp-audit-report.json"), inventory)
    print(render_audit_text(json_view), end="")
    counts = json_view.counts()
    assert counts["total"] == 20, counts
    assert (counts["critical"], counts["high"], counts["medium"], counts["low"]) == (3, 6, 6, 5)
    assert counts["matched"] == 20 and counts["unmatched"] == 0, counts
    assert all(m.server_source == "~/.claude/settings.json" for m in json_view.matched)
    sarif_view = build_audit_view(load_audit_report(HERE / "mcp-audit-report.sarif"), inventory)
    sarif_counts = sarif_view.counts()
    assert sarif_counts["total"] == 20, sarif_counts
    assert sarif_counts["critical"] == 3 and sarif_counts["high"] == 6, sarif_counts
    assert sarif_view.report.manifest == "acme-ops-server", sarif_view.report.manifest
    print("JSON and SARIF reports agree: 20 findings, all matched to acme-ops-server.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
