"""Incident replay: slice 5.

Slices 1 to 4 each answer one question on its own: what is in my
configs, what changed, what looks risky, and what would my policy
say about a recorded call. An incident asks all four at once, in
order: what did the machine look like before, what did the policy
allow while things were happening, and what does the machine look
like now?

A replay loads a snapshot pair and a decision receipt log and
builds one ordered timeline:

- the before snapshot, at its recorded time;
- every receipt, in the order it was issued;
- the config changes from the snapshot diff, placed just before
  the after snapshot, because the diff tells me a change happened
  between the two snapshots, not the minute it happened;
- the after snapshot, at its recorded time.

Receipts are the agent-policy-kit signed kind (see that repo's
docs/receipts.md): one decision, signed with HMAC-SHA256 at the
moment it was made. When I pass the receipt key, each receipt is
verified here and a tampered one fails loudly in the timeline.
Without a key, a receipt is shown as unverified, never as verified.
Plain unsigned decision entries (decision, rule, action, and a
time, with no signature) are also accepted, and are labelled
unsigned so nobody mistakes them for the signed kind.

Nothing here runs a tool call, changes a config, or trusts a
receipt it has not checked. It reads three files and tells the
story they already contain, in order.
"""

from __future__ import annotations

import hashlib
import hmac
import html
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mcp_trust_console.snapshot import Diff, diff_snapshot_dicts

RECEIPT_VERSION = 1
RECEIPT_ALGORITHM = "HMAC-SHA256"
_SIGNED_FIELDS = (
    "version",
    "algorithm",
    "policy",
    "rule",
    "decision",
    "reason",
    "action",
    "issued_at",
)


class ReplayError(ValueError):
    """Raised when a receipt log or a replay input is malformed."""


@dataclass
class Receipt:
    policy: str
    decision: str
    action: dict[str, Any]
    issued_at: str
    rule: str | None = None
    reason: str = ""
    receipt_id: str | None = None
    signature: str | None = None
    version: int | None = None
    algorithm: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def signed(self) -> bool:
        return self.signature is not None

    def tool(self) -> str:
        return str(self.action.get("tool", "?"))

    def agent(self) -> str:
        return str(self.action.get("agent", ""))

    def to_dict(self) -> dict[str, object]:
        return {
            "policy": self.policy,
            "rule": self.rule,
            "decision": self.decision,
            "reason": self.reason,
            "action": self.action,
            "issued_at": self.issued_at,
            "receipt_id": self.receipt_id,
            "signed": self.signed,
        }


def _canonical(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def _payload_of(receipt: Receipt) -> dict[str, Any]:
    return {
        "version": receipt.version,
        "algorithm": receipt.algorithm,
        "policy": receipt.policy,
        "rule": receipt.rule,
        "decision": receipt.decision,
        "reason": receipt.reason,
        "action": receipt.action,
        "issued_at": receipt.issued_at,
    }


def verify_receipt(receipt: Receipt, key: str | bytes | None = None) -> str:
    """Return verified, failed, unverified, or unsigned for one receipt.

    Verified needs the key: the HMAC is rebuilt over the canonical
    payload and the receipt id is rebuilt from that same payload.
    Without a key a signed receipt is unverified, which is a
    different thing from failed, and the timeline keeps them apart.
    """
    if not receipt.signed:
        return "unsigned"
    payload = _payload_of(receipt)
    expected_id = "rcpt-" + hashlib.sha256(_canonical(payload)).hexdigest()[:16]
    if receipt.receipt_id != expected_id:
        return "failed"
    if receipt.version != RECEIPT_VERSION or receipt.algorithm != RECEIPT_ALGORITHM:
        return "failed"
    if key is None:
        return "unverified"
    key_bytes = key.encode("utf-8") if isinstance(key, str) else bytes(key)
    expected_sig = hmac.new(key_bytes, _canonical(payload), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_sig, str(receipt.signature)):
        return "failed"
    return "verified"


def receipt_from_dict(data: object, index: int) -> Receipt:
    if not isinstance(data, dict):
        raise ReplayError(f"receipt {index}: entry must be an object")
    action = data.get("action")
    if not isinstance(action, dict):
        raise ReplayError(f"receipt {index}: action must be an object")
    decision = data.get("decision")
    if not isinstance(decision, str) or not decision:
        raise ReplayError(f"receipt {index}: decision must be a non-empty string")
    issued = data.get("issued_at") or data.get("timestamp") or data.get("time") or ""
    return Receipt(
        policy=str(data.get("policy", "")),
        decision=decision,
        action=action,
        issued_at=str(issued),
        rule=data.get("rule") if isinstance(data.get("rule"), str) else None,
        reason=str(data.get("reason", "")),
        receipt_id=str(data["receipt_id"]) if data.get("receipt_id") else None,
        signature=str(data["signature"]) if data.get("signature") else None,
        version=data.get("version") if isinstance(data.get("version"), int) else None,
        algorithm=str(data["algorithm"]) if data.get("algorithm") else None,
        raw=dict(data),
    )


def load_receipts(source: str | Path) -> list[Receipt]:
    """Load a receipt log: JSONL, a JSON list, or a receipts object."""
    path = Path(source)
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ReplayError(f"{path}: receipt log is empty")
    entries: list[Any]
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        try:
            entries = [json.loads(line) for line in text.splitlines() if line.strip()]
        except json.JSONDecodeError as exc:
            raise ReplayError(f"{path}: invalid receipt line: {exc}") from exc
    else:
        if isinstance(parsed, dict) and "receipts" in parsed:
            entries = parsed["receipts"]
        elif isinstance(parsed, list):
            entries = parsed
        elif isinstance(parsed, dict):
            entries = [parsed]
        else:
            raise ReplayError(f"{path}: receipt log must hold a list or an object")
    if not isinstance(entries, list) or not entries:
        raise ReplayError(f"{path}: receipt log holds no receipts")
    receipts = [receipt_from_dict(entry, i) for i, entry in enumerate(entries)]
    receipts.sort(key=lambda r: r.issued_at)
    return receipts


@dataclass
class Step:
    kind: str  # "snapshot", "receipt", or "change"
    title: str
    detail: str = ""
    at: str = ""
    decision: str | None = None
    verification: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "title": self.title,
            "detail": self.detail,
            "at": self.at,
            "decision": self.decision,
            "verification": self.verification,
        }


@dataclass
class Replay:
    before: dict[str, object]
    after: dict[str, object]
    receipts: list[Receipt]
    diff: Diff
    steps: list[Step] = field(default_factory=list)
    verifications: list[str] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        out = {"steps": len(self.steps), "receipts": len(self.receipts)}
        for name in ("added", "removed", "changed", "unchanged"):
            out[name] = self.diff.summary()[name]
        for decision in ("allow", "deny", "confirm"):
            out[decision] = sum(1 for r in self.receipts if r.decision == decision)
        out["failed"] = sum(1 for v in self.verifications if v == "failed")
        return out

    @property
    def ok(self) -> bool:
        return "failed" not in self.verifications

    def to_dict(self) -> dict[str, object]:
        return {
            "counts": self.counts(),
            "ok": self.ok,
            "diff": self.diff.to_dict(),
            "receipts": [
                {**r.to_dict(), "verification": v}
                for r, v in zip(self.receipts, self.verifications, strict=True)
            ],
            "steps": [s.to_dict() for s in self.steps],
        }


def build_replay(
    before: dict[str, object],
    after: dict[str, object],
    receipts: list[Receipt],
    key: str | bytes | None = None,
) -> Replay:
    diff = diff_snapshot_dicts(before, after)
    verifications = [verify_receipt(r, key) for r in receipts]
    steps: list[Step] = []
    steps.append(
        Step(
            kind="snapshot",
            title="Before snapshot",
            detail=f"hash {str(before.get('hash', ''))[:16]}, {_summary_line(before)}",
            at=str(before.get("created_at", "")),
        )
    )
    for receipt, verification in zip(receipts, verifications, strict=True):
        label = f"{receipt.agent()} {receipt.tool()}".strip()
        rule = receipt.rule or "policy default"
        steps.append(
            Step(
                kind="receipt",
                title=f"Policy {receipt.decision}: {label}",
                detail=f"decided by {rule}. {receipt.reason}".strip(),
                at=receipt.issued_at,
                decision=receipt.decision,
                verification=verification,
            )
        )
    for change in diff.added:
        detail = (
            change.after.get("url")
            or change.after.get("command")
            or change.after.get("description")
            or ""
        )
        steps.append(
            Step(
                kind="change",
                title=f"{change.kind[:-1]} added: {change.key}",
                detail=str(detail),
                at=str(after.get("created_at", "")),
            )
        )
    for change in diff.removed:
        steps.append(
            Step(
                kind="change",
                title=f"{change.kind[:-1]} removed: {change.key}",
                at=str(after.get("created_at", "")),
            )
        )
    for change in diff.changed:
        fields = ", ".join(change.fields) if change.fields else "hash"
        parts = "; ".join(
            f"{name}: {change.before.get(name)!r} to {change.after.get(name)!r}"
            for name in change.fields
        )
        steps.append(
            Step(
                kind="change",
                title=f"{change.kind[:-1]} changed: {change.key} (fields: {fields})",
                detail=parts,
                at=str(after.get("created_at", "")),
            )
        )
    steps.append(
        Step(
            kind="snapshot",
            title="After snapshot",
            detail=f"hash {str(after.get('hash', ''))[:16]}, {_summary_line(after)}",
            at=str(after.get("created_at", "")),
        )
    )
    return Replay(
        before=before,
        after=after,
        receipts=receipts,
        diff=diff,
        steps=steps,
        verifications=verifications,
    )


def _summary_line(snapshot: dict[str, object]) -> str:
    summary = snapshot.get("summary")
    if isinstance(summary, dict):
        return (
            f"{summary.get('servers', 0)} servers, {summary.get('hooks', 0)} hooks, "
            f"{summary.get('skills', 0)} skills"
        )
    return "no summary recorded"


def render_replay_text(replay: Replay) -> str:
    counts = replay.counts()
    lines = [
        "Incident replay: "
        f"{counts['steps']} steps, {counts['receipts']} receipts "
        f"({counts['allow']} allow, {counts['deny']} deny, {counts['confirm']} confirm), "
        f"config {counts['added']} added, {counts['removed']} removed, "
        f"{counts['changed']} changed, {counts['unchanged']} unchanged."
    ]
    for i, step in enumerate(replay.steps, start=1):
        stamp = f" at {step.at}" if step.at else ""
        lines.append(f"{i}. [{step.kind}] {step.title}{stamp}")
        if step.verification:
            lines.append(f"    receipt verification: {step.verification}")
        if step.detail:
            lines.append(f"    {step.detail}")
    if not replay.ok:
        lines.append(
            f"Receipt verification failures: {counts['failed']} "
            "(a receipt was changed after it was signed, or the key is wrong)"
        )
    return "\n".join(lines) + "\n"


def render_replay_html(replay: Replay) -> str:
    counts = replay.counts()
    cards = []
    for i, step in enumerate(replay.steps):
        verify = (
            f"<p>Receipt verification: {_e(step.verification)}</p>" if step.verification else ""
        )
        decision = f"<p>Decision: {_e(step.decision)}</p>" if step.decision else ""
        cards.append(
            f'<section class="step" data-step="{i}">'
            f"<h2>Step {i + 1} of {len(replay.steps)}: {_e(step.kind)}</h2>"
            f"<p><strong>{_e(step.title)}</strong></p>"
            f"<p>{_e(step.at)}</p>{decision}{verify}"
            f"<p>{_e(step.detail)}</p></section>"
        )
    fail = (
        f"<p><strong>Receipt verification failures: {counts['failed']}.</strong> "
        "A receipt was changed after it was signed, or the key is wrong.</p>"
        if not replay.ok
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>MCP Trust Console - incident replay</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 2rem; max-width: 900px; }}
.step {{ border: 1px solid #ccc; padding: 1rem; margin-bottom: 1rem; }}
button {{ margin-right: 0.5rem; padding: 0.4rem 0.8rem; }}
</style></head><body>
<h1>Incident replay</h1>
<p>{counts["receipts"]} policy receipts and a snapshot pair, in order.
{counts["added"]} added, {counts["removed"]} removed, {counts["changed"]} changed.
Nothing was executed and nothing was modified.</p>
{fail}
<p><button id="prev" type="button">Previous step</button>
<button id="next" type="button">Next step</button>
<button id="all" type="button">Show all steps</button></p>
{"".join(cards)}
<script>
var steps = document.querySelectorAll('.step'), cur = 0;
function show(i) {{ cur = Math.max(0, Math.min(i, steps.length - 1));
  steps.forEach(function (s, j) {{ s.style.display = j === cur ? '' : 'none'; }}); }}
document.getElementById('prev').onclick = function () {{ show(cur - 1); }};
document.getElementById('next').onclick = function () {{ show(cur + 1); }};
document.getElementById('all').onclick = function () {{
  steps.forEach(function (s) {{ s.style.display = ''; }}); }};
if (steps.length) {{ show(0); }}
</script>
</body></html>
"""


def _e(value: object) -> str:
    return html.escape(str(value))
