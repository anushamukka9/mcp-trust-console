"""Benchmark smoke: time an inventory scan over a synthetic tree."""

from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

from mcp_trust_console.inventory import scan_inventory


def run(rounds: int = 20) -> dict[str, float]:
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        cfg = home / ".claude"
        cfg.mkdir(parents=True)
        servers = {f"server-{i}": {"command": "node", "args": ["srv.js"]} for i in range(25)}
        (cfg / "settings.json").write_text(json.dumps({"mcpServers": servers}), encoding="utf-8")
        start = time.perf_counter()
        for _ in range(rounds):
            inv = scan_inventory(home)
        elapsed = time.perf_counter() - start
    assert len(inv.servers) == 25
    return {"scans_per_sec": rounds / elapsed, "rounds": float(rounds)}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
