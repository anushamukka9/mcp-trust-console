"""Build a tiny fake home, scan it, and print the summary.

Run: python examples/example_inventory.py
"""

import json
import tempfile
from pathlib import Path

from mcp_trust_console import scan_inventory
from mcp_trust_console.render import render_html


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        cfg = home / ".claude"
        cfg.mkdir(parents=True)
        sample = Path(__file__).parent / "sample-configs" / "claude-settings.json"
        (cfg / "settings.json").write_text(sample.read_text(encoding="utf-8"))
        inv = scan_inventory(home)
        print(json.dumps(inv.summary(), indent=2))
        out = home / "inventory.html"
        out.write_text(render_html(inv), encoding="utf-8")
        print(f"page written inside the temp dir ({len(out.read_text())} bytes)")


if __name__ == "__main__":
    main()
