"""Command line: scan, then write one HTML page or a JSON report.

With --snapshot-out it also writes a hash-stamped snapshot file.
With --diff-against SNAPSHOT it prints a plain diff of the current
scan against that snapshot and exits 1 when anything changed, so it
can gate a script the way a test would. With --checks it prints the
slice 3 trust flags (remote endpoints, pre-approved hooks, stale
trust hashes) and exits 1 when any flag is found. With --gate plus
--policy and --calls it runs the slice 4 policy gate view over a
recorded set of tool calls and exits 1 when an expectation in the
call file moves. A denied call that was expected to be denied is a
pass, not a failure. With --replay plus --before, --after, and
--receipts it builds the slice 5 incident replay page and exits 1
when a signed receipt fails verification under --receipt-key.
With --audit-report REPORT it opens an mcp-audit JSON or SARIF
report, renders its findings next to the config entries they
match in the current inventory, and exits 1 when the report
holds any critical or high finding.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

from mcp_trust_console.audit_import import (
    AuditImportError,
    build_audit_view,
    load_audit_report,
    render_audit_html,
    render_audit_text,
)
from mcp_trust_console.checks import render_checks_text, run_checks
from mcp_trust_console.gate import GateError, load_calls, load_policy, render_gate_text, run_gate
from mcp_trust_console.inventory import scan_inventory
from mcp_trust_console.render import render_html
from mcp_trust_console.replay import (
    ReplayError,
    build_replay,
    load_receipts,
    render_replay_html,
    render_replay_text,
)
from mcp_trust_console.snapshot import (
    diff_snapshots,
    load_snapshot,
    render_diff_text,
    write_snapshot,
)


def _now() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mcp-trust-console",
        description="Read-only inventory of agent configs on this machine.",
    )
    parser.add_argument(
        "--home", default=str(Path.home()), help="Home directory to scan (default: your home)"
    )
    parser.add_argument(
        "--project", default=None, help="Optional project directory for project-local configs"
    )
    parser.add_argument(
        "--out",
        default="mcp-trust-inventory.html",
        help="Output file (default: mcp-trust-inventory.html)",
    )
    parser.add_argument("--format", choices=("html", "json"), default="html")
    parser.add_argument(
        "--snapshot-out",
        default=None,
        help="Also write a hash-stamped snapshot JSON to this path",
    )
    parser.add_argument(
        "--checks",
        action="store_true",
        help="Print trust checks and exit 1 when any flag is found",
    )
    parser.add_argument(
        "--diff-against",
        default=None,
        help="Diff the current scan against this snapshot file and print the diff",
    )
    parser.add_argument(
        "--gate",
        action="store_true",
        help="Run the policy gate view; needs --policy and --calls",
    )
    parser.add_argument("--policy", default=None, help="Policy file (JSON, or YAML with PyYAML)")
    parser.add_argument("--calls", default=None, help="Recorded tool calls file (JSON or JSONL)")
    parser.add_argument(
        "--replay",
        action="store_true",
        help="Build the incident replay page; needs --before, --after, and --receipts",
    )
    parser.add_argument("--before", default=None, help="Before snapshot file for --replay")
    parser.add_argument("--after", default=None, help="After snapshot file for --replay")
    parser.add_argument("--receipts", default=None, help="Decision receipt log for --replay")
    parser.add_argument(
        "--receipt-key",
        default=None,
        help="Receipt key for verifying signed receipts in --replay",
    )
    parser.add_argument(
        "--audit-report",
        default=None,
        help="Open an mcp-audit JSON or SARIF report next to the current inventory",
    )
    args = parser.parse_args(argv)

    if args.audit_report:
        try:
            report = load_audit_report(Path(args.audit_report))
        except (OSError, AuditImportError, ValueError) as exc:
            print(f"error: cannot read audit report: {exc}", file=sys.stderr)
            return 2
        inv_for_audit = scan_inventory(
            Path(args.home), Path(args.project) if args.project else None
        )
        view = build_audit_view(report, inv_for_audit)
        out = Path(args.out)
        if args.format == "json":
            out.write_text(json.dumps(view.to_dict(), indent=2), encoding="utf-8")
        else:
            out.write_text(render_audit_html(view), encoding="utf-8")
        print(render_audit_text(view), end="")
        print(f"Wrote {out}")
        counts = view.counts()
        return 1 if counts["critical"] or counts["high"] else 0

    if args.replay:
        if not args.before or not args.after or not args.receipts:
            print(
                "error: --replay needs --before, --after, and --receipts",
                file=sys.stderr,
            )
            return 2
        try:
            replay = build_replay(
                load_snapshot(Path(args.before)),
                load_snapshot(Path(args.after)),
                load_receipts(Path(args.receipts)),
                key=args.receipt_key,
            )
        except (OSError, ReplayError, ValueError) as exc:
            print(f"error: cannot build replay: {exc}", file=sys.stderr)
            return 2
        out = Path(args.out)
        if args.format == "json":
            out.write_text(json.dumps(replay.to_dict(), indent=2), encoding="utf-8")
        else:
            out.write_text(render_replay_html(replay), encoding="utf-8")
        print(render_replay_text(replay), end="")
        print(f"Wrote {out}")
        return 0 if replay.ok else 1

    gate = None
    if args.gate:
        if not args.policy or not args.calls:
            print("error: --gate needs --policy and --calls", file=sys.stderr)
            return 2
        try:
            gate = run_gate(load_policy(Path(args.policy)), load_calls(Path(args.calls)))
        except (OSError, GateError, ValueError) as exc:
            print(f"error: cannot run policy gate: {exc}", file=sys.stderr)
            return 2

    inv = scan_inventory(Path(args.home), Path(args.project) if args.project else None)
    checks = run_checks(inv)
    stamp = _now()
    diff = None
    if args.diff_against:
        try:
            old = load_snapshot(Path(args.diff_against))
        except (OSError, ValueError) as exc:
            print(f"error: cannot read snapshot: {exc}", file=sys.stderr)
            return 2
        diff = diff_snapshots(old, inv)
    out = Path(args.out)
    if args.format == "json":
        payload: dict[str, object] = dict(inv.to_dict())
        payload["checks"] = checks.to_dict()
        if diff is not None:
            payload["diff"] = diff.to_dict()
        if gate is not None:
            payload["gate"] = gate.to_dict()
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    else:
        out.write_text(render_html(inv, stamp, gate=gate), encoding="utf-8")
    if args.snapshot_out:
        snap = write_snapshot(inv, Path(args.snapshot_out), stamp)
        print(f"Snapshot hash {str(snap['hash'])[:16]} written to {args.snapshot_out}")
    s = inv.summary()
    print(
        f"{s['servers']} servers, {s['hooks']} hooks, {s['skills']} skills "
        f"from {s['files_found']} files. Wrote {out}"
    )
    if args.checks:
        print(render_checks_text(checks), end="")
    if diff is not None:
        print(render_diff_text(diff, str(old.get("hash", ""))), end="")
    if gate is not None:
        print(render_gate_text(gate), end="")
    if inv.errors:
        print(f"warning: {len(inv.errors)} parse problem(s)", file=sys.stderr)
    if diff is not None and diff.has_changes():
        return 1
    if args.checks and checks.findings:
        return 1
    if gate is not None and not gate.ok:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
