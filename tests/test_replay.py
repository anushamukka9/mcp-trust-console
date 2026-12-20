import json

import pytest

from mcp_trust_console.cli import main
from mcp_trust_console.replay import (
    ReplayError,
    build_replay,
    load_receipts,
    render_replay_html,
    render_replay_text,
    verify_receipt,
)
from mcp_trust_console.snapshot import load_snapshot

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
REPLAY = ROOT / "examples" / "replay"
DEMO_KEY = "demo-replay-key-not-a-real-secret-0123456789"


def _replay(key=DEMO_KEY):
    return build_replay(
        load_snapshot(REPLAY / "before.json"),
        load_snapshot(REPLAY / "after.json"),
        load_receipts(REPLAY / "receipts.jsonl"),
        key=key,
    )


def test_example_replay_counts_and_order():
    replay = _replay()
    counts = replay.counts()
    assert counts["receipts"] == 4
    assert (counts["allow"], counts["confirm"], counts["deny"]) == (2, 1, 1)
    assert (counts["added"], counts["changed"], counts["removed"]) == (1, 1, 0)
    kinds = [s.kind for s in replay.steps]
    assert kinds[0] == "snapshot" and kinds[-1] == "snapshot"
    assert kinds[1:5] == ["receipt"] * 4
    assert kinds[5:7] == ["change"] * 2
    titles = " ".join(s.title for s in replay.steps)
    assert "remote-docs" in titles and "hook added" in titles


def test_receipts_verify_with_demo_key_and_fail_without_it():
    replay = _replay()
    assert replay.ok
    assert replay.verifications == ["verified"] * 4
    wrong = _replay(key="a-completely-different-key-0123456789")
    assert wrong.verifications == ["failed"] * 4
    assert not wrong.ok


def test_signed_receipt_without_key_is_unverified_not_verified():
    replay = _replay(key=None)
    assert replay.verifications == ["unverified"] * 4
    assert replay.ok


def test_tampered_receipt_fails(tmp_path):
    lines = (REPLAY / "receipts.jsonl").read_text().splitlines()
    data = json.loads(lines[0])
    data["decision"] = "deny"
    path = tmp_path / "tampered.jsonl"
    path.write_text(json.dumps(data) + "\n")
    receipts = load_receipts(path)
    assert verify_receipt(receipts[0], DEMO_KEY) == "failed"


def test_unsigned_entry_is_labelled_unsigned(tmp_path):
    path = tmp_path / "plain.json"
    path.write_text(
        json.dumps(
            [
                {
                    "policy": "p",
                    "decision": "allow",
                    "rule": "r",
                    "reason": "fine",
                    "action": {"tool": "kb.search"},
                    "issued_at": "2026-12-02T10:00:00-05:00",
                }
            ]
        )
    )
    receipts = load_receipts(path)
    assert verify_receipt(receipts[0], DEMO_KEY) == "unsigned"


def test_load_receipts_sorts_and_rejects_bad_files(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text('{"decision": "allow"}\n')
    with pytest.raises(ReplayError):
        load_receipts(path)
    empty = tmp_path / "empty.jsonl"
    empty.write_text("")
    with pytest.raises(ReplayError):
        load_receipts(empty)


def test_render_text_and_html_escape_and_step():
    replay = _replay()
    text = render_replay_text(replay)
    assert "Incident replay:" in text and "Policy deny" in text
    page = render_replay_html(replay)
    assert "Previous step" in page and "Next step" in page and "Show all steps" in page
    assert "Step 1 of" in page


def test_cli_replay_html_and_json(tmp_path, capsys):
    out = tmp_path / "replay.html"
    code = main(
        [
            "--replay",
            "--before",
            str(REPLAY / "before.json"),
            "--after",
            str(REPLAY / "after.json"),
            "--receipts",
            str(REPLAY / "receipts.jsonl"),
            "--receipt-key",
            DEMO_KEY,
            "--out",
            str(out),
        ]
    )
    assert code == 0
    assert "Incident replay" in out.read_text()
    assert "Incident replay:" in capsys.readouterr().out
    out_json = tmp_path / "replay.json"
    code = main(
        [
            "--replay",
            "--before",
            str(REPLAY / "before.json"),
            "--after",
            str(REPLAY / "after.json"),
            "--receipts",
            str(REPLAY / "receipts.jsonl"),
            "--receipt-key",
            DEMO_KEY,
            "--out",
            str(out_json),
            "--format",
            "json",
        ]
    )
    assert code == 0
    data = json.loads(out_json.read_text())
    assert data["counts"]["receipts"] == 4 and data["ok"] is True


def test_cli_replay_wrong_key_exits_1(tmp_path):
    out = tmp_path / "replay.html"
    code = main(
        [
            "--replay",
            "--before",
            str(REPLAY / "before.json"),
            "--after",
            str(REPLAY / "after.json"),
            "--receipts",
            str(REPLAY / "receipts.jsonl"),
            "--receipt-key",
            "a-completely-different-key-0123456789",
            "--out",
            str(out),
        ]
    )
    assert code == 1


def test_cli_replay_missing_input_exits_2(tmp_path, capsys):
    code = main(["--replay", "--out", str(tmp_path / "x.html")])
    assert code == 2
    assert "--before" in capsys.readouterr().err
