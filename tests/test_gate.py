import json
from pathlib import Path

import pytest

from mcp_trust_console.cli import main
from mcp_trust_console.gate import (
    GateError,
    load_calls,
    load_policy,
    load_policy_text,
    render_gate_text,
    run_gate,
)

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples" / "policy-gate"


def test_demo_policy_and_calls_all_match_expectations():
    report = run_gate(load_policy(DEMO / "policy.json"), load_calls(DEMO / "tool-calls.json"))
    assert report.ok
    assert report.counts() == {"allow": 2, "confirm": 2, "deny": 4, "total": 8}
    by_name = {r.call.name: r for r in report.results}
    assert by_name["small refund pauses for a human"].rule == "small-refund-pauses"
    assert by_name["refund one dollar over the ceiling"].rule == "large-refund-denied"
    assert by_name["an unlisted tool falls to the default"].rule is None
    assert "policy default" in by_name["an unlisted tool falls to the default"].reason


def test_approve_is_read_as_confirm(tmp_path):
    path = tmp_path / "p.json"
    path.write_text(
        json.dumps(
            {
                "name": "p",
                "default": "deny",
                "rules": [{"name": "pause", "decision": "approve", "match": {"tool": "pay"}}],
            }
        )
    )
    report = run_gate(
        load_policy(path),
        load_calls(_calls(tmp_path, [{"tool": "pay", "agent": "a"}])),
    )
    assert report.results[0].decision == "confirm"


def _calls(tmp_path, actions):
    path = tmp_path / "calls.json"
    path.write_text(json.dumps([{"name": f"c{i}", "action": a} for i, a in enumerate(actions)]))
    return path


def test_pasted_json_policy_loads_and_bad_policy_fails():
    policy = load_policy_text('{"name": "x", "default": "deny", "rules": []}')
    assert policy.name == "x"
    with pytest.raises(GateError):
        load_policy_text(
            '{"name": "x", "rules": [{"name": "r", "decision": "maybe", "match": {"tool": "t"}}]}'
        )
    with pytest.raises(GateError):
        load_policy_text("not json")


def test_glob_and_arg_operators(tmp_path):
    policy = load_policy_text(
        json.dumps(
            {
                "name": "ops",
                "default": "deny",
                "rules": [
                    {
                        "name": "ci-free",
                        "decision": "allow",
                        "match": {"tool": "ci.*"},
                    },
                    {
                        "name": "big-query-pauses",
                        "decision": "confirm",
                        "match": {
                            "tool": "warehouse.query",
                            "args.row_limit": {"gt": 100000},
                        },
                    },
                ],
            }
        )
    )
    calls = load_calls(
        _calls(
            tmp_path,
            [
                {"tool": "ci.rerun", "agent": "a"},
                {"tool": "warehouse.query", "agent": "a", "args": {"row_limit": 200000}},
                {"tool": "warehouse.query", "agent": "a", "args": {"row_limit": 10}},
            ],
        )
    )
    decisions = [r.decision for r in run_gate(policy, calls).results]
    assert decisions == ["allow", "confirm", "deny"]


def test_render_and_cli_gate(tmp_path, capsys):
    out = tmp_path / "page.html"
    code = main(
        [
            "--home",
            str(tmp_path),
            "--out",
            str(out),
            "--gate",
            "--policy",
            str(DEMO / "policy.json"),
            "--calls",
            str(DEMO / "tool-calls.json"),
        ]
    )
    assert code == 0
    text = capsys.readouterr().out
    assert "Policy gate: console-demo-policy" in text
    assert "[confirm] small refund pauses for a human" in text
    page = out.read_text(encoding="utf-8")
    assert "Policy gate" in page
    assert "small-refund-pauses" in page
    report = run_gate(load_policy(DEMO / "policy.json"), load_calls(DEMO / "tool-calls.json"))
    assert "decided by small-refund-pauses" in render_gate_text(report)


def test_cli_gate_json_payload(tmp_path):
    out = tmp_path / "report.json"
    code = main(
        [
            "--home",
            str(tmp_path),
            "--out",
            str(out),
            "--format",
            "json",
            "--gate",
            "--policy",
            str(DEMO / "policy.json"),
            "--calls",
            str(DEMO / "tool-calls.json"),
        ]
    )
    assert code == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["gate"]["counts"] == {"allow": 2, "confirm": 2, "deny": 4, "total": 8}
    assert payload["gate"]["ok"] is True


def test_cli_gate_missing_files_is_error(tmp_path, capsys):
    code = main(["--home", str(tmp_path), "--out", str(tmp_path / "x.html"), "--gate"])
    assert code == 2
    assert "needs --policy and --calls" in capsys.readouterr().err
