import re
from pathlib import Path

from mcp_trust_console import __version__

ROOT = Path(__file__).resolve().parent.parent


def test_version_in_sync():
    text = (ROOT / "pyproject.toml").read_text()
    m = re.search(r'^version = "([^"]+)"', text, re.M)
    assert m and m.group(1) == __version__


def test_no_em_dashes_in_source():
    bad = []
    for p in list((ROOT / "src").rglob("*.py")) + [ROOT / "README.md"]:
        if "\u2014" in p.read_text(encoding="utf-8"):
            bad.append(str(p))
    assert bad == []
