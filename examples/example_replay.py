"""Replay the bundled incident: a snapshot pair plus a receipt log.

Run: python examples/example_replay.py

The story: on Dec 2 the machine had two servers and one hook. That
evening the policy allowed a search, paused a small refund for a
human, and denied a user delete. By the Dec 3 snapshot, the remote
docs endpoint had moved and a new Stop hook was calling out to a
remote URL. The replay puts those receipts and those changes in
one order, and verifies every receipt with the demo key.

The demo key is printed in this file on purpose. It signs only the
bundled example receipts. A real receipt key is a secret and never
belongs in a repo.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mcp_trust_console.replay import build_replay, load_receipts, render_replay_text
from mcp_trust_console.snapshot import load_snapshot

DEMO_KEY = "demo-replay-key-not-a-real-secret-0123456789"
HERE = Path(__file__).resolve().parent / "replay"


def main() -> int:
    before = load_snapshot(HERE / "before.json")
    after = load_snapshot(HERE / "after.json")
    receipts = load_receipts(HERE / "receipts.jsonl")
    replay = build_replay(before, after, receipts, key=DEMO_KEY)
    print(render_replay_text(replay), end="")
    counts = replay.counts()
    assert counts["receipts"] == 4, counts
    assert counts["allow"] == 2 and counts["confirm"] == 1 and counts["deny"] == 1, counts
    assert counts["added"] == 1 and counts["changed"] == 1, counts
    assert replay.ok, "every bundled receipt should verify with the demo key"
    assert all(v == "verified" for v in replay.verifications), replay.verifications
    print("All 4 receipts verified with the demo key, as expected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
