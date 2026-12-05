"""Command line: scan, then write one HTML page or a JSON report.

With --snapshot-out it also writes a hash-stamped snapshot file.
With --diff-against SNAPSHOT it prints a plain diff of the current
scan against that snapshot and exits 1 when anything changed, so it
can gate a script the way a test would. With --checks it prints the
slice 3 trust flags (remote endpoints, pre-approved hooks, stale
trust hashes) and exits 1 when any flag is found.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

from mcp_trust_console.checks import render_checks_text, run_checks
from mcp_trust_console.inventory import scan_inventory
from mcp_trust_console.render import render_html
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
    args = parser.parse_args(argv)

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
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    else:
        out.write_text(render_html(inv, stamp), encoding="utf-8")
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
    if inv.errors:
        print(f"warning: {len(inv.errors)} parse problem(s)", file=sys.stderr)
    if diff is not None and diff.has_changes():
        return 1
    if args.checks and checks.findings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
