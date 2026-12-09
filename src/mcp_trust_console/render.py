"""Render an inventory as one self-contained local HTML page.

No external assets, no scripts that phone home. The page is a file
you open on your own machine, which is the whole point.
"""

from __future__ import annotations

import html

from mcp_trust_console.checks import run_checks
from mcp_trust_console.gate import GateReport
from mcp_trust_console.inventory import Inventory


def _e(value: object) -> str:
    return html.escape(str(value))


def _row(cells: list[object]) -> str:
    return "<tr>" + "".join(f"<td>{_e(c)}</td>" for c in cells) + "</tr>"


def _gate_block(gate: GateReport | None) -> str:
    if gate is None:
        return ""
    rows = (
        "".join(
            _row(
                [
                    r.decision,
                    r.call.name,
                    str(r.call.action.get("tool", "")),
                    r.rule or "policy default",
                    r.reason,
                ]
            )
            for r in gate.results
        )
        or '<tr><td colspan="5">No calls were run.</td></tr>'
    )
    counts = gate.counts()
    return (
        "<h2>Policy gate</h2>"
        f"<p>Policy {_e(gate.policy.name)}: {counts['allow']} allow, "
        f"{counts['deny']} deny, {counts['confirm']} confirm "
        f"out of {counts['total']} recorded calls. "
        "Nothing was executed.</p>"
        "<table><tr><th>Decision</th><th>Call</th><th>Tool</th>"
        "<th>Deciding rule</th><th>Reason</th></tr>"
        f"{rows}</table>"
    )


def render_html(inv: Inventory, generated_at: str = "", gate: GateReport | None = None) -> str:
    s = inv.summary()
    rows_servers = (
        "".join(
            _row([x.name, x.tool, x.transport, x.url or x.command, x.source]) for x in inv.servers
        )
        or '<tr><td colspan="5">No MCP servers found.</td></tr>'
    )
    rows_hooks = (
        "".join(_row([x.event, x.tool, x.command, x.source]) for x in inv.hooks)
        or '<tr><td colspan="4">No hooks found.</td></tr>'
    )
    rows_skills = (
        "".join(_row([x.name, x.tool, x.description, x.source]) for x in inv.skills)
        or '<tr><td colspan="4">No skills found.</td></tr>'
    )
    report = run_checks(inv)
    rows_checks = "".join(
        _row([f.severity, f.check, f.subject, f.risk, f.citation()]) for f in report.findings
    ) or (
        '<tr><td colspan="5">No trust flags. No remote endpoints, '
        "pre-approved hooks, or stale trust hashes found.</td></tr>"
    )
    checks_block = (
        "<h2>Trust checks</h2>"
        "<table><tr><th>Severity</th><th>Check</th><th>Subject</th>"
        "<th>Risk</th><th>Config line</th></tr>"
        f"{rows_checks}</table>"
    )
    errors = "".join(f"<li>{_e(e)}</li>" for e in inv.errors)
    error_block = f"<h2>Parse problems</h2><ul>{errors}</ul>" if errors else ""
    found = "".join(f"<li>{_e(f)}</li>" for f in inv.files_found)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>MCP Trust Console - config inventory</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 2rem; max-width: 1100px; }}
table {{ border-collapse: collapse; width: 100%; margin-bottom: 2rem; }}
th, td {{ border: 1px solid #ccc; padding: 0.4rem 0.6rem; text-align: left;
  vertical-align: top; word-break: break-word; }}
th {{ background: #f2f2f2; }}
</style></head><body>
<h1>What is in my agent configs?</h1>
<p>Read-only inventory generated locally{_e(" at " + generated_at if generated_at else "")}.
Nothing was uploaded and nothing was modified.</p>
<p><strong>{s["servers"]}</strong> MCP servers, <strong>{s["hooks"]}</strong> hooks,
<strong>{s["skills"]}</strong> skills, from <strong>{s["files_found"]}</strong>
config locations found ({s["files_missing"]} known locations not present).</p>
<h2>MCP servers</h2>
<table><tr><th>Name</th><th>Tool</th><th>Transport</th><th>Endpoint or command</th>
<th>Source file</th></tr>{rows_servers}</table>
<h2>Hooks</h2>
<table><tr><th>Event</th><th>Tool</th><th>Command</th><th>Source file</th></tr>
{rows_hooks}</table>
<h2>Skills</h2>
<table><tr><th>Name</th><th>Tool</th><th>Description</th><th>Source file</th></tr>
{rows_skills}</table>
{checks_block}
{_gate_block(gate)}
{error_block}
<h2>Config files found</h2><ul>{found}</ul>
</body></html>
"""
