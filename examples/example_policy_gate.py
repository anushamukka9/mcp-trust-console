"""Run the policy gate view on the bundled demo policy and calls.

Run: python examples/example_policy_gate.py

Expected summary line: 8 calls, 2 allow, 4 deny, 2 confirm, and no
expectation mismatches. Each call prints the decision and the rule
that decided it. Nothing is executed and nothing is recorded.
"""

from pathlib import Path

from mcp_trust_console.gate import load_calls, load_policy, render_gate_text, run_gate

HERE = Path(__file__).parent / "policy-gate"


def main() -> None:
    policy = load_policy(HERE / "policy.json")
    calls = load_calls(HERE / "tool-calls.json")
    report = run_gate(policy, calls)
    print(render_gate_text(report), end="")
    print(f"Expectations held: {report.ok}")


if __name__ == "__main__":
    main()
