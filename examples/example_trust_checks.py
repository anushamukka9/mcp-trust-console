"""Run the slice 3 trust checks on the clean and injected fixtures.

Run: python examples/example_trust_checks.py

The clean config should print no flags. The injected config, the one
that looks like the November story, should print one of each: a
remote endpoint, a plain-text remote endpoint, a pre-approved hook
that fetches remote code, a trust hash that no longer matches, and a
stored trust hash for a hook that is not there anymore.
"""

import tempfile
from pathlib import Path

from mcp_trust_console import run_checks, scan_inventory
from mcp_trust_console.checks import render_checks_text

SAMPLES = Path(__file__).parent / "sample-configs"


def _scan(sample: str) -> object:
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        cfg = home / ".claude"
        cfg.mkdir(parents=True)
        (cfg / "settings.json").write_text((SAMPLES / sample).read_text(encoding="utf-8"))
        return scan_inventory(home)


def main() -> None:
    for sample in ("clean-settings.json", "injected-settings.json"):
        print(f"== {sample}")
        print(render_checks_text(run_checks(_scan(sample))), end="")
        print()


if __name__ == "__main__":
    main()
