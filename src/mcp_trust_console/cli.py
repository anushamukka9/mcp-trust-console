"""Command line: scan, then write one HTML page or a JSON report."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

from mcp_trust_console.inventory import scan_inventory
from mcp_trust_console.render import render_html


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
    args = parser.parse_args(argv)

    inv = scan_inventory(Path(args.home), Path(args.project) if args.project else None)
    out = Path(args.out)
    if args.format == "json":
        out.write_text(json.dumps(inv.to_dict(), indent=2), encoding="utf-8")
    else:
        stamp = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        out.write_text(render_html(inv, stamp), encoding="utf-8")
    s = inv.summary()
    print(
        f"{s['servers']} servers, {s['hooks']} hooks, {s['skills']} skills "
        f"from {s['files_found']} files. Wrote {out}"
    )
    if inv.errors:
        print(f"warning: {len(inv.errors)} parse problem(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
