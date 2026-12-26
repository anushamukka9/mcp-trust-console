"""mcp-audit report import: the console handoff.

mcp-audit audits one MCP server manifest and writes a report.
This console inventories the configs on a machine. The handoff
between them is a file: run mcp-audit, save its JSON or SARIF
report, and open that report here, next to the config entries
the findings came from.

Two report shapes are read, both exactly as mcp-audit writes
them today:

- JSON: {"manifest": name, "summary": {...}, "findings": [...]},
  where each finding carries check_id, severity, target, title,
  explanation, remediation, and severity_rationale.
- SARIF 2.1.0: runs[0].results, where each result carries a
  ruleId, a level, a message, a logical location naming the
  target, and the severity, remediation, and rationale in its
  properties. The manifest name is the run artifact uri.

Matching to the inventory is honest about what a report knows.
A finding names a manifest and a target like tool:run_shell.
It does not name a config file. So a finding is matched to an
inventory server when the manifest name matches that server
name, or when the target names that server, and matched to a
config source only through that server. Findings that match no
server in the current inventory are shown as unmatched, never
guessed onto a server they might not belong to.

Nothing here runs mcp-audit, runs a server, or changes a
config. It reads one report file and, when given one, one
inventory, and renders what the report already said.
"""

from __future__ import annotations

import html
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SEVERITIES = ("critical", "high", "medium", "low")
_SARIF_LEVEL_TO_SEVERITY = {"error": "high", "warning": "medium", "note": "low"}


class AuditImportError(ValueError):
    """Raised when an mcp-audit report is missing or malformed."""


@dataclass
class AuditFinding:
    check_id: str
    severity: str
    target: str
    title: str
    explanation: str = ""
    remediation: str = ""
    severity_rationale: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "check_id": self.check_id,
            "severity": self.severity,
            "target": self.target,
            "title": self.title,
            "explanation": self.explanation,
            "remediation": self.remediation,
            "severity_rationale": self.severity_rationale,
        }


@dataclass
class AuditReportData:
    manifest: str
    source_format: str
    findings: list[AuditFinding] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        out = {name: 0 for name in SEVERITIES}
        for finding in self.findings:
            out[finding.severity] += 1
        out["total"] = len(self.findings)
        return out

    def to_dict(self) -> dict[str, object]:
        return {
            "manifest": self.manifest,
            "source_format": self.source_format,
            "counts": self.counts(),
            "findings": [f.to_dict() for f in self.findings],
        }


def _finding_from_json(data: object, index: int) -> AuditFinding:
    if not isinstance(data, dict):
        raise AuditImportError(f"finding {index}: entry must be an object")
    severity = str(data.get("severity", "")).strip().lower()
    if severity not in SEVERITIES:
        raise AuditImportError(f"finding {index}: severity must be one of {SEVERITIES}")
    check_id = str(data.get("check_id", "")).strip()
    target = str(data.get("target", "")).strip()
    title = str(data.get("title", "")).strip()
    if not check_id or not target or not title:
        raise AuditImportError(f"finding {index}: check_id, target, and title are required")
    return AuditFinding(
        check_id=check_id,
        severity=severity,
        target=target,
        title=title,
        explanation=str(data.get("explanation", "")),
        remediation=str(data.get("remediation", "")),
        severity_rationale=str(data.get("severity_rationale", "")),
    )


def _finding_from_sarif(
    result: object, index: int, rules: dict[str, dict[str, Any]]
) -> AuditFinding:
    if not isinstance(result, dict):
        raise AuditImportError(f"sarif result {index}: entry must be an object")
    check_id = str(result.get("ruleId", "")).strip()
    if not check_id:
        raise AuditImportError(f"sarif result {index}: ruleId is required")
    props = result.get("properties") if isinstance(result.get("properties"), dict) else {}
    severity = str(props.get("severity", "")).strip().lower()
    if severity not in SEVERITIES:
        severity = _SARIF_LEVEL_TO_SEVERITY.get(str(result.get("level", "")).lower(), "medium")
    target = str(props.get("target", "")).strip()
    if not target:
        locations = result.get("locations") or []
        if locations and isinstance(locations[0], dict):
            logical = locations[0].get("logicalLocations") or []
            if logical and isinstance(logical[0], dict):
                target = str(logical[0].get("name", "")).strip()
    message = ""
    if isinstance(result.get("message"), dict):
        message = str(result["message"].get("text", ""))
    rule = rules.get(check_id, {})
    title = str(rule.get("name", "")).strip() or message.split(":")[0].strip() or check_id
    explanation = message
    if message.startswith(title):
        explanation = message[len(title) :].lstrip(": ").strip()
    fix_prefix = " Fix: "
    remediation = str(props.get("remediation", "")).strip()
    if fix_prefix in explanation:
        explanation, tail = explanation.split(fix_prefix, 1)
        explanation = explanation.strip()
        if not remediation:
            remediation = tail.strip()
    return AuditFinding(
        check_id=check_id,
        severity=severity,
        target=target or "server",
        title=title,
        explanation=explanation,
        remediation=remediation,
        severity_rationale=str(props.get("severity_rationale", "") or ""),
    )


def load_audit_report(source: str | Path) -> AuditReportData:
    """Load an mcp-audit JSON or SARIF report from a file."""
    path = Path(source)
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AuditImportError(f"{path}: report is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise AuditImportError(f"{path}: report must be a JSON object")
    if "runs" in parsed:
        return _load_sarif(parsed, path)
    findings_raw = parsed.get("findings")
    if not isinstance(findings_raw, list):
        raise AuditImportError(f"{path}: JSON report needs a findings list")
    manifest = str(parsed.get("manifest", "")).strip()
    if not manifest:
        raise AuditImportError(f"{path}: JSON report needs a manifest name")
    findings = [_finding_from_json(entry, i) for i, entry in enumerate(findings_raw)]
    findings.sort(key=lambda f: (SEVERITIES.index(f.severity), f.check_id, f.target))
    return AuditReportData(manifest=manifest, source_format="json", findings=findings)


def _load_sarif(parsed: dict[str, Any], path: Path) -> AuditReportData:
    runs = parsed.get("runs")
    if not isinstance(runs, list) or not runs or not isinstance(runs[0], dict):
        raise AuditImportError(f"{path}: SARIF report needs a non-empty runs list")
    run = runs[0]
    driver = {}
    tool = run.get("tool")
    if isinstance(tool, dict) and isinstance(tool.get("driver"), dict):
        driver = tool["driver"]
    if driver and str(driver.get("name", "")) not in ("", "mcp-audit"):
        raise AuditImportError(f"{path}: SARIF driver is {driver.get('name')!r}, not mcp-audit")
    rules: dict[str, dict[str, Any]] = {}
    for rule in driver.get("rules") or []:
        if isinstance(rule, dict) and rule.get("id"):
            rules[str(rule["id"])] = rule
    manifest = ""
    artifacts = run.get("artifacts") or []
    if artifacts and isinstance(artifacts[0], dict):
        location = artifacts[0].get("location")
        if isinstance(location, dict):
            manifest = str(location.get("uri", "")).strip()
    run_props = run.get("properties") if isinstance(run.get("properties"), dict) else {}
    manifest = manifest or str(run_props.get("manifest", "")).strip() or "unknown manifest"
    results = run.get("results")
    if not isinstance(results, list):
        raise AuditImportError(f"{path}: SARIF run needs a results list")
    findings = [_finding_from_sarif(entry, i, rules) for i, entry in enumerate(results)]
    findings.sort(key=lambda f: (SEVERITIES.index(f.severity), f.check_id, f.target))
    return AuditReportData(manifest=manifest, source_format="sarif", findings=findings)


@dataclass
class MatchedFinding:
    finding: AuditFinding
    server_name: str = ""
    server_tool: str = ""
    server_source: str = ""

    @property
    def matched(self) -> bool:
        return bool(self.server_name)

    def to_dict(self) -> dict[str, object]:
        return {
            **self.finding.to_dict(),
            "server_name": self.server_name,
            "server_tool": self.server_tool,
            "server_source": self.server_source,
            "matched": self.matched,
        }


@dataclass
class AuditView:
    report: AuditReportData
    matched: list[MatchedFinding] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        out = self.report.counts()
        out["matched"] = sum(1 for m in self.matched if m.matched)
        out["unmatched"] = sum(1 for m in self.matched if not m.matched)
        return out

    def to_dict(self) -> dict[str, object]:
        return {
            "manifest": self.report.manifest,
            "source_format": self.report.source_format,
            "counts": self.counts(),
            "findings": [m.to_dict() for m in self.matched],
        }


def build_audit_view(report: AuditReportData, inventory: object | None = None) -> AuditView:
    """Match each finding to an inventory server, when one fits.

    A server fits when its name is the manifest name, or when the
    finding target names the server (targets look like
    tool:run_shell or server:name + other, so a bare server name
    in the target counts, a tool name alone does not).
    """
    servers: list[Any] = []
    if inventory is not None:
        servers = list(getattr(inventory, "servers", []) or [])
    matched: list[MatchedFinding] = []
    for finding in report.findings:
        hit = None
        for server in servers:
            name = str(getattr(server, "name", ""))
            if not name:
                continue
            if name.lower() == report.manifest.lower() or name.lower() in finding.target.lower():
                hit = server
                break
        if hit is None:
            matched.append(MatchedFinding(finding=finding))
        else:
            matched.append(
                MatchedFinding(
                    finding=finding,
                    server_name=str(getattr(hit, "name", "")),
                    server_tool=str(getattr(hit, "tool", "")),
                    server_source=str(getattr(hit, "source", "")),
                )
            )
    return AuditView(report=report, matched=matched)


def render_audit_text(view: AuditView) -> str:
    counts = view.counts()
    lines = [
        f"mcp-audit report for {view.report.manifest} ({view.report.source_format}): "
        f"{counts['total']} finding(s), critical={counts['critical']}, "
        f"high={counts['high']}, medium={counts['medium']}, low={counts['low']}; "
        f"{counts['matched']} matched to a config entry, {counts['unmatched']} unmatched."
    ]
    if not view.matched:
        lines.append("No findings. Nice manifest.")
    for item in view.matched:
        finding = item.finding
        lines.append(f"[{finding.severity.upper():8}] {finding.target} - {finding.title}")
        lines.append(f"           check {finding.check_id}")
        if item.matched:
            lines.append(
                f"           config: server {item.server_name} ({item.server_tool}) "
                f"in {item.server_source}"
            )
        else:
            lines.append("           config: no matching server in the current inventory")
        if finding.remediation:
            lines.append(f"           fix: {finding.remediation}")
    return "\n".join(lines) + "\n"


def render_audit_html(view: AuditView) -> str:
    counts = view.counts()
    cards = []
    for item in view.matched:
        finding = item.finding
        config = (
            f"Server {_e(item.server_name)} ({_e(item.server_tool)}) in "
            f"<code>{_e(item.server_source)}</code>"
            if item.matched
            else "No matching server in the current inventory. "
            "The report names a manifest, not a config file, so this "
            "finding is not guessed onto a server."
        )
        rationale = (
            f"<p>Why {finding.severity}: {_e(finding.severity_rationale)}</p>"
            if finding.severity_rationale
            else ""
        )
        cards.append(
            '<section class="finding">'
            f"<h2>[{_e(finding.severity)}] {_e(finding.title)}</h2>"
            f"<p>Target <code>{_e(finding.target)}</code>, check "
            f"<code>{_e(finding.check_id)}</code></p>"
            f"<p>{_e(finding.explanation)}</p>{rationale}"
            f"<p><strong>Config:</strong> {config}</p>"
            f"<p><strong>Fix:</strong> {_e(finding.remediation)}</p></section>"
        )
    body = "\n".join(cards) if cards else "<p>No findings. Nice manifest.</p>"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>MCP Trust Console - mcp-audit report</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 2rem; max-width: 900px; }}
.finding {{ border: 1px solid #ccc; padding: 1rem; margin-bottom: 1rem; }}
code {{ background: #f3f4f6; padding: 0.1rem 0.3rem; }}
</style></head><body>
<h1>mcp-audit report: {_e(view.report.manifest)}</h1>
<p>{counts["total"]} finding(s) from a {view.report.source_format} report:
{counts["critical"]} critical, {counts["high"]} high, {counts["medium"]} medium,
{counts["low"]} low. {counts["matched"]} matched to a config entry in the
current inventory, {counts["unmatched"]} unmatched.
Nothing was executed and nothing was modified.</p>
{body}
</body></html>
"""


def _e(value: object) -> str:
    return html.escape(str(value))
