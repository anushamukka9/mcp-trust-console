"""Policy gate view: slice 4.

Slices 1 to 3 answered what is in my configs and what looks risky.
This slice answers a different question: if an agent makes these
tool calls, what would my policy say about each one, and which rule
decided it?

The policy format mirrors agent-policy-kit, the policy-as-code repo
in this suite, so a policy I already wrote there runs here without
translation. Rules are checked in order, the first match wins, and
the policy default applies when nothing matches. Decisions are
allow, deny, or confirm. Confirm is the elicitation pause: the call
does not run until a human who is right there says yes. A policy
written for agent-policy-kit may say approve instead; that is read
as confirm here, because the console shows the pause, it does not
run the approval workflow itself.

Nothing here executes a tool call, opens a network connection, or
writes an approval record. It is a dry run over a recorded set of
calls, which is what makes it safe to paste a policy in and look.
"""

from __future__ import annotations

import fnmatch
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DECISIONS = ("allow", "deny", "confirm")
_ALIASES = {"approve": "confirm", "approval": "confirm"}


class GateError(ValueError):
    """Raised when a policy or a call set is malformed."""


def _norm_decision(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise GateError(f"{where}: decision must be a string")
    decision = _ALIASES.get(value.strip().lower(), value.strip().lower())
    if decision not in DECISIONS:
        raise GateError(f"{where}: decision must be one of {DECISIONS}, got {value!r}")
    return decision


@dataclass
class Rule:
    name: str
    decision: str
    description: str = ""
    match: dict[str, Any] = field(default_factory=dict)


@dataclass
class Policy:
    name: str
    default: str = "deny"
    description: str = ""
    rules: list[Rule] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "default": self.default,
            "description": self.description,
            "rules": [
                {
                    "name": r.name,
                    "decision": r.decision,
                    "description": r.description,
                    "match": r.match,
                }
                for r in self.rules
            ],
        }


@dataclass
class ToolCall:
    name: str
    action: dict[str, Any]
    expect: str | None = None


@dataclass
class GateDecision:
    call: ToolCall
    decision: str
    rule: str | None
    reason: str

    @property
    def passed(self) -> bool | None:
        if self.call.expect is None:
            return None
        return self.decision == self.call.expect

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.call.name,
            "action": self.call.action,
            "decision": self.decision,
            "rule": self.rule,
            "reason": self.reason,
            "expect": self.call.expect,
            "passed": self.passed,
        }


@dataclass
class GateReport:
    policy: Policy
    results: list[GateDecision] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        out = {d: 0 for d in DECISIONS}
        for result in self.results:
            out[result.decision] += 1
        out["total"] = len(self.results)
        return out

    @property
    def failures(self) -> list[GateDecision]:
        return [r for r in self.results if r.passed is False]

    @property
    def ok(self) -> bool:
        return not self.failures

    def to_dict(self) -> dict[str, object]:
        return {
            "policy": self.policy.name,
            "counts": self.counts(),
            "ok": self.ok,
            "results": [r.to_dict() for r in self.results],
        }


def policy_from_dict(data: object, where: str = "policy") -> Policy:
    if not isinstance(data, dict):
        raise GateError(f"{where}: policy must be an object")
    name = data.get("name")
    if not isinstance(name, str) or not name:
        raise GateError(f"{where}: policy needs a string name")
    default = _norm_decision(data.get("default", "deny"), f"{where} default")
    raw_rules = data.get("rules", [])
    if not isinstance(raw_rules, list):
        raise GateError(f"{where}: rules must be a list")
    rules: list[Rule] = []
    seen: set[str] = set()
    for i, raw in enumerate(raw_rules):
        spot = f"{where} rule[{i}]"
        if not isinstance(raw, dict):
            raise GateError(f"{spot}: rule must be an object")
        rname = raw.get("name")
        if not isinstance(rname, str) or not rname:
            raise GateError(f"{spot}: rule needs a string name")
        if rname in seen:
            raise GateError(f"{spot}: duplicate rule name {rname!r}")
        seen.add(rname)
        match = raw.get("match")
        if not isinstance(match, dict) or not match:
            raise GateError(f"{spot}: match must be a non-empty object")
        rules.append(
            Rule(
                name=rname,
                decision=_norm_decision(raw.get("decision"), spot),
                description=str(raw.get("description", "")),
                match=match,
            )
        )
    return Policy(
        name=name,
        default=default,
        description=str(data.get("description", "")),
        rules=rules,
    )


def load_policy(source: str | Path) -> Policy:
    """Load a policy from a JSON file, or a YAML file when PyYAML is present."""
    path = Path(source)
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".yaml", ".yml"):
        try:
            import yaml
        except ImportError as exc:
            raise GateError(
                f"{path}: YAML policies need PyYAML; save the policy as JSON "
                "or install agent-policy-kit, which brings PyYAML with it"
            ) from exc
        try:
            data = yaml.safe_load(text)
        except Exception as exc:
            raise GateError(f"{path}: invalid YAML: {exc}") from exc
        return policy_from_dict(data, str(path))
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise GateError(f"{path}: invalid JSON: {exc}") from exc
    return policy_from_dict(data, str(path))


def load_policy_text(text: str) -> Policy:
    """Load a policy pasted as JSON text. This is the paste-in path."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise GateError(f"policy text: invalid JSON: {exc}") from exc
    return policy_from_dict(data, "policy text")


def _coerce_call(entry: object, index: int) -> ToolCall:
    if not isinstance(entry, dict):
        raise GateError(f"call {index}: entry must be an object")
    if "action" in entry:
        action = entry["action"]
        name = str(entry.get("name") or f"call-{index + 1}")
        expect_raw = entry.get("expect")
    elif "tool" in entry:
        action = {k: v for k, v in entry.items() if k not in ("name", "expect")}
        name = str(entry.get("name") or f"call-{index + 1}")
        expect_raw = entry.get("expect")
    else:
        raise GateError(f"call {index}: entry needs an action object or a tool field")
    if not isinstance(action, dict) or "tool" not in action:
        raise GateError(f"call {index}: action needs at least a tool field")
    expect = _norm_decision(expect_raw, f"call {index} expect") if expect_raw else None
    return ToolCall(name=name, action=action, expect=expect)


def load_calls(source: str | Path) -> list[ToolCall]:
    """Load recorded calls from a JSON list, a calls object, or JSONL."""
    path = Path(source)
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise GateError(f"{path}: call file is empty")
    entries: list[Any]
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        entries = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        if isinstance(parsed, dict) and "calls" in parsed:
            entries = parsed["calls"]
        elif isinstance(parsed, dict) and "scenarios" in parsed:
            entries = parsed["scenarios"]
        elif isinstance(parsed, list):
            entries = parsed
        elif isinstance(parsed, dict):
            entries = [parsed]
        else:
            raise GateError(f"{path}: call file must hold a list or an object")
    if not isinstance(entries, list) or not entries:
        raise GateError(f"{path}: call file holds no calls")
    return [_coerce_call(entry, i) for i, entry in enumerate(entries)]


def _lookup(action: dict[str, Any], dotted: str) -> tuple[bool, Any]:
    current: Any = action
    for part in dotted.split("."):
        if not isinstance(current, dict) or part not in current:
            return False, None
        current = current[part]
    return True, current


def _match_string(pattern: str, value: Any, action: dict[str, Any]) -> bool:
    if not isinstance(value, str):
        return False
    resolved = pattern
    for placeholder in re.findall(r"\{([^{}]+)\}", pattern):
        found, val = _lookup(action, placeholder)
        if found and val is not None:
            resolved = resolved.replace("{" + placeholder + "}", str(val))
    if resolved.startswith("regex:"):
        return re.fullmatch(resolved[len("regex:") :], value) is not None
    return fnmatch.fnmatchcase(value, resolved)


def _apply_op(op: str, operand: Any, actual: Any, found: bool, action: dict[str, Any]) -> bool:
    if op == "exists":
        return found == operand
    if not found:
        return False
    if op == "eq":
        return actual == operand
    if op == "ne":
        return actual != operand
    if op in ("gt", "gte", "lt", "lte"):
        if isinstance(actual, bool) or isinstance(operand, bool):
            return False
        if not isinstance(actual, (int, float)) or not isinstance(operand, (int, float)):
            return False
        return {
            "gt": actual > operand,
            "gte": actual >= operand,
            "lt": actual < operand,
            "lte": actual <= operand,
        }[op]
    if op == "in":
        return isinstance(operand, list) and actual in operand
    if op == "not_in":
        return isinstance(operand, list) and actual not in operand
    if op == "regex":
        return isinstance(actual, str) and re.fullmatch(str(operand), actual) is not None
    if op == "glob":
        return _match_string(str(operand), actual, action)
    if op == "contains":
        return isinstance(actual, str) and str(operand) in actual
    return False


def _match_value(spec: Any, actual: Any, found: bool, action: dict[str, Any]) -> bool:
    if isinstance(spec, dict):
        return all(_apply_op(op, operand, actual, found, action) for op, operand in spec.items())
    if isinstance(spec, str):
        return _match_string(spec, actual, action)
    return found and actual == spec and type(actual) is type(spec)


def _matches(match: dict[str, Any], action: dict[str, Any]) -> bool:
    for key, spec in match.items():
        if key == "any_of":
            if not isinstance(spec, list) or not any(
                isinstance(group, dict) and _matches(group, action) for group in spec
            ):
                return False
            continue
        found, actual = _lookup(action, key)
        if not _match_value(spec, actual, found, action):
            return False
    return True


def evaluate_call(policy: Policy, call: ToolCall) -> GateDecision:
    for rule in policy.rules:
        if _matches(rule.match, call.action):
            reason = rule.description or f"Rule {rule.name} matched."
            return GateDecision(call=call, decision=rule.decision, rule=rule.name, reason=reason)
    return GateDecision(
        call=call,
        decision=policy.default,
        rule=None,
        reason=f"No rule matched, so the policy default ({policy.default}) applied.",
    )


def run_gate(policy: Policy, calls: list[ToolCall]) -> GateReport:
    return GateReport(policy=policy, results=[evaluate_call(policy, c) for c in calls])


def render_gate_text(report: GateReport) -> str:
    counts = report.counts()
    lines = [
        f"Policy gate: {report.policy.name} "
        f"({counts['total']} calls: {counts['allow']} allow, "
        f"{counts['deny']} deny, {counts['confirm']} confirm)"
    ]
    for result in report.results:
        tool = result.call.action.get("tool", "?")
        agent = result.call.action.get("agent", "")
        label = f"{agent} {tool}".strip()
        rule = result.rule or "policy default"
        mark = ""
        if result.passed is True:
            mark = " (as expected)"
        elif result.passed is False:
            mark = f" (EXPECTED {result.call.expect}, MISMATCH)"
        lines.append(f"[{result.decision}] {result.call.name}: {label} - decided by {rule}{mark}")
        lines.append(f"    {result.reason}")
    if report.failures:
        lines.append(f"Expectation mismatches: {len(report.failures)}")
    return "\n".join(lines) + "\n"
