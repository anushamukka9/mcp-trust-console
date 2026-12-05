"""Trust checks over an inventory: slice 3.

Slice 1 listed what is there and slice 2 showed what changed. This
slice flags the three things I actually worry about after the
November Postman story:

- a server that talks to a remote endpoint, because my prompts and
  tool results leave this machine and go to whoever runs it;
- a hook that is pre-approved in the config, because it runs without
  asking me, so a quiet edit to it inherits trust it never earned;
- a trust hash stored in the config that no longer matches the hook
  content it was stored for, because that mismatch is exactly what a
  silent edit looks like.

Every finding names the risk in one sentence and cites the config
file and the line the flag came from, so I can open the file and
check it with my own eyes. A flag is a prompt to look, not a verdict:
a remote endpoint you chose on purpose is fine, and the finding
still lists it so the choice stays visible.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from urllib.parse import urlparse

from mcp_trust_console.inventory import Inventory
from mcp_trust_console.parsers import HookEntry, TrustRecord

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


@dataclass
class Finding:
    check: str
    severity: str  # "critical", "high", or "medium"
    subject: str
    tool: str
    source: str
    line: int = 0
    line_text: str = ""
    risk: str = ""
    detail: str = ""

    def citation(self) -> str:
        if self.line:
            return f"{self.source}:{self.line}"
        return self.source

    def to_dict(self) -> dict[str, object]:
        return {
            "check": self.check,
            "severity": self.severity,
            "subject": self.subject,
            "tool": self.tool,
            "source": self.source,
            "line": self.line,
            "line_text": self.line_text,
            "citation": self.citation(),
            "risk": self.risk,
            "detail": self.detail,
        }


def hook_content_hash(hook: HookEntry) -> str:
    """SHA-256 over the hook content a trust hash is stored for.

    The canonical form covers the fields that decide what runs: the
    event, the hook name, and the command. A stored hash also counts
    as matching when it is the plain SHA-256 of the command alone,
    since that is the other form configs use in practice.
    """
    canonical = json.dumps(
        {"command": hook.command, "event": hook.event, "name": hook.name},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def hook_command_hash(hook: HookEntry) -> str:
    return hashlib.sha256(hook.command.encode("utf-8")).hexdigest()


def _hash_matches(declared: str, hook: HookEntry) -> bool:
    wanted = declared.strip().lower()
    if not wanted:
        return True
    return wanted in (hook_content_hash(hook), hook_command_hash(hook))


def is_local_host(host: str) -> bool:
    host = host.strip().lower().strip("[]")
    return host in LOCAL_HOSTS or host.endswith(".local")


def _remote_endpoint_findings(inv: Inventory, out: list[Finding]) -> None:
    for server in inv.servers:
        if not server.url:
            continue
        parsed = urlparse(server.url)
        host = parsed.hostname or ""
        if not host or is_local_host(host):
            continue
        if parsed.scheme == "https":
            check, severity = "remote_endpoint", "high"
            risk = (
                "This server runs on someone else's machine, so prompts and "
                "tool results leave yours and go to whoever operates it."
            )
        else:
            check, severity = "insecure_remote_endpoint", "critical"
            risk = (
                "This remote endpoint is not HTTPS, so prompts and tool "
                "results cross the network in plain text on the way there."
            )
        out.append(
            Finding(
                check=check,
                severity=severity,
                subject=server.name,
                tool=server.tool,
                source=server.source,
                line=server.line,
                line_text=server.line_text,
                risk=risk,
                detail=server.url,
            )
        )


def _hook_findings(inv: Inventory, out: list[Finding]) -> None:
    for hook in inv.hooks:
        if hook.approved:
            out.append(
                Finding(
                    check="auto_approved_hook",
                    severity="high",
                    subject=f"{hook.event} hook",
                    tool=hook.tool,
                    source=hook.source,
                    line=hook.line,
                    line_text=hook.line_text,
                    risk=(
                        "A pre-approved hook runs without asking you, so a "
                        "silent edit to it inherits trust it never earned."
                    ),
                    detail=hook.command,
                )
            )
        lowered = f" {hook.command.lower()} "
        if (
            " curl " in lowered
            or " wget " in lowered
            or "http://" in lowered
            or ("https://" in lowered and ("|" in hook.command or ">" in hook.command))
        ):
            out.append(
                Finding(
                    check="hook_remote_fetch",
                    severity="high",
                    subject=f"{hook.event} hook",
                    tool=hook.tool,
                    source=hook.source,
                    line=hook.line,
                    line_text=hook.line_text,
                    risk=(
                        "This hook reaches out to the network when it runs, "
                        "so what it fetches can change without your config "
                        "changing at all."
                    ),
                    detail=hook.command,
                )
            )


def _trust_record_findings(inv: Inventory, out: list[Finding]) -> None:
    for record in inv.trust_records:
        match = _match_hook(record, inv.hooks)
        if match is None:
            out.append(
                Finding(
                    check="trust_hash_orphan",
                    severity="medium",
                    subject=record.subject or "stored trust hash",
                    tool=record.tool,
                    source=record.source,
                    line=record.line,
                    line_text=record.line_text,
                    risk=(
                        "This stored trust hash names a hook that is no "
                        "longer in the config, so the approval it records "
                        "points at nothing."
                    ),
                    detail=f"stored hash {record.declared_hash[:16]}",
                )
            )
            continue
        if not _hash_matches(record.declared_hash, match):
            out.append(
                Finding(
                    check="trust_hash_mismatch",
                    severity="critical",
                    subject=f"{match.event} hook",
                    tool=match.tool,
                    source=record.source,
                    line=record.line,
                    line_text=record.line_text,
                    risk=(
                        "The stored trust hash does not match the current "
                        "hook content, so the hook that runs today is not "
                        "the hook that was approved."
                    ),
                    detail=(
                        f"stored {record.declared_hash[:16]} does not match "
                        f"current {hook_content_hash(match)[:16]}"
                    ),
                )
            )


def _match_hook(record: TrustRecord, hooks: list[HookEntry]) -> HookEntry | None:
    for hook in hooks:
        if record.command and hook.command == record.command:
            if not record.event or hook.event == record.event:
                return hook
        elif record.event and hook.event == record.event and not record.command:
            if not record.subject or record.subject in (hook.event, hook.name, hook.command):
                return hook
    # A record keyed only by subject can still name a hook command.
    for hook in hooks:
        if record.subject and record.subject in (hook.command, hook.name):
            return hook
    return None


@dataclass
class CheckReport:
    findings: list[Finding] = field(default_factory=list)

    def summary(self) -> dict[str, int]:
        out = {"total": len(self.findings)}
        for severity in ("critical", "high", "medium"):
            out[severity] = sum(1 for f in self.findings if f.severity == severity)
        return out

    def to_dict(self) -> dict[str, object]:
        return {"summary": self.summary(), "findings": [f.to_dict() for f in self.findings]}


def run_checks(inv: Inventory) -> CheckReport:
    """Run every slice 3 check over an inventory. Pure, no file IO."""
    findings: list[Finding] = []
    _remote_endpoint_findings(inv, findings)
    _hook_findings(inv, findings)
    _trust_record_findings(inv, findings)
    order = {"critical": 0, "high": 1, "medium": 2}
    findings.sort(key=lambda f: (order.get(f.severity, 3), f.check, f.subject))
    return CheckReport(findings=findings)


def render_checks_text(report: CheckReport) -> str:
    """Plain text findings, one block per flag, with its citation."""
    s = report.summary()
    lines = [
        "Trust checks: "
        f"{s['total']} flag(s) ({s['critical']} critical, {s['high']} high, "
        f"{s['medium']} medium)."
    ]
    if not report.findings:
        lines.append("No remote endpoints, pre-approved hooks, or stale trust hashes found.")
        return "\n".join(lines) + "\n"
    for f in report.findings:
        lines.append(f"[{f.severity}] {f.check}: {f.subject} ({f.tool})")
        lines.append(f"    at {f.citation()}" + (f": {f.line_text}" if f.line_text else ""))
        lines.append(f"    risk: {f.risk}")
        if f.detail:
            lines.append(f"    saw: {f.detail}")
    return "\n".join(lines) + "\n"
