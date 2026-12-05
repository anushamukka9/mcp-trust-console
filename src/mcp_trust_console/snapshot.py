"""Snapshot an inventory and diff a later scan against it.

A snapshot is one JSON file I can keep next to my configs. It stores
every server, hook, and skill the inventory found, plus a SHA-256
hash for each entry and one hash for the whole set. The per-entry
hash is the trust hash for that entry: if a server endpoint, a hook
command, or a skill description changes, its hash changes, even when
the name stays the same. That is the change the Postman story was
about, a quiet edit that a plain list of names would miss.

Diffing is plain on purpose. Added, removed, and changed, with the
field that changed named for servers and hooks. No scoring, no
verdict. Slice 3 adds the risk flags.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from mcp_trust_console.inventory import Inventory

SNAPSHOT_VERSION = 1


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


# Location metadata, not content: a trust hash must not change just
# because an entry moved to a different line in its config file.
_NON_CONTENT = {"hash", "line", "line_text"}


def entry_hash(entry: dict[str, object]) -> str:
    """SHA-256 of one entry's content, ignoring hash and line fields."""
    clean = {k: v for k, v in entry.items() if k not in _NON_CONTENT}
    return hashlib.sha256(_canonical(clean).encode("utf-8")).hexdigest()


def _with_hashes(entries: list[dict[str, object]]) -> list[dict[str, object]]:
    out = []
    for entry in entries:
        copied = dict(entry)
        copied["hash"] = entry_hash(copied)
        out.append(copied)
    return out


def build_snapshot(inv: Inventory, created_at: str = "") -> dict[str, object]:
    """Build the snapshot dict for an inventory. Pure, no file IO."""
    data = inv.to_dict()
    body: dict[str, object] = {
        "version": SNAPSHOT_VERSION,
        "created_at": created_at,
        "summary": data["summary"],
        "servers": _with_hashes(data["servers"]),  # type: ignore[arg-type]
        "hooks": _with_hashes(data["hooks"]),  # type: ignore[arg-type]
        "skills": _with_hashes(data["skills"]),  # type: ignore[arg-type]
        "files_found": data["files_found"],
    }
    body["hash"] = entry_hash(
        {
            "servers": body["servers"],
            "hooks": body["hooks"],
            "skills": body["skills"],
        }
    )
    return body


def write_snapshot(inv: Inventory, path: Path, created_at: str = "") -> dict[str, object]:
    snap = build_snapshot(inv, created_at)
    path.write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
    return snap


def load_snapshot(path: Path) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != SNAPSHOT_VERSION:
        raise ValueError(f"{path}: not a version {SNAPSHOT_VERSION} snapshot")
    return data


def _key(kind: str, entry: dict[str, object]) -> str:
    if kind == "hooks":
        return f"{entry.get('tool')}:{entry.get('event')}:{entry.get('name')}:{entry.get('source')}"
    return f"{entry.get('tool')}:{entry.get('name')}:{entry.get('source')}"


@dataclass
class Change:
    kind: str
    key: str
    fields: list[str] = field(default_factory=list)
    before: dict[str, object] = field(default_factory=dict)
    after: dict[str, object] = field(default_factory=dict)


@dataclass
class Diff:
    added: list[Change] = field(default_factory=list)
    removed: list[Change] = field(default_factory=list)
    changed: list[Change] = field(default_factory=list)
    unchanged: int = 0

    def has_changes(self) -> bool:
        return bool(self.added or self.removed or self.changed)

    def summary(self) -> dict[str, int]:
        return {
            "added": len(self.added),
            "removed": len(self.removed),
            "changed": len(self.changed),
            "unchanged": self.unchanged,
        }

    def to_dict(self) -> dict[str, object]:
        def dump(c: Change) -> dict[str, object]:
            return {
                "kind": c.kind,
                "key": c.key,
                "fields": list(c.fields),
                "before": c.before,
                "after": c.after,
            }

        return {
            "summary": self.summary(),
            "added": [dump(c) for c in self.added],
            "removed": [dump(c) for c in self.removed],
            "changed": [dump(c) for c in self.changed],
        }


def _diff_kind(
    kind: str,
    old_entries: list[dict[str, object]],
    new_entries: list[dict[str, object]],
    diff: Diff,
) -> None:
    def grouped(entries: list[dict[str, object]]) -> dict[str, list[dict[str, object]]]:
        out: dict[str, list[dict[str, object]]] = {}
        for e in entries:
            out.setdefault(_key(kind, e), []).append(e)
        return out

    old_g, new_g = grouped(old_entries), grouped(new_entries)
    for key in sorted(set(old_g) | set(new_g)):
        olds = list(old_g.get(key, []))
        news = list(new_g.get(key, []))
        # Entries with an identical trust hash are unchanged, even
        # when several hooks share one event and name.
        remaining_new: list[dict[str, object]] = []
        for entry in news:
            match = next((o for o in olds if entry_hash(o) == entry_hash(entry)), None)
            if match is not None:
                olds.remove(match)
                diff.unchanged += 1
            else:
                remaining_new.append(entry)
        news = remaining_new
        for before, after in zip(olds, news, strict=False):
            fields = sorted(
                k
                for k in set(before) | set(after)
                if k not in _NON_CONTENT and before.get(k) != after.get(k)
            )
            diff.changed.append(
                Change(kind=kind, key=key, fields=fields, before=before, after=after)
            )
        for entry in olds[len(news) :]:
            diff.removed.append(Change(kind=kind, key=key, before=entry))
        for entry in news[len(olds) :]:
            diff.added.append(Change(kind=kind, key=key, after=entry))


def diff_snapshot_dicts(old: dict[str, object], new: dict[str, object]) -> Diff:
    """Diff two loaded snapshots. Handy for the bundled examples."""
    diff = Diff()
    for kind in ("servers", "hooks", "skills"):
        _diff_kind(
            kind,
            old.get(kind, []),  # type: ignore[arg-type]
            new.get(kind, []),  # type: ignore[arg-type]
            diff,
        )
    return diff


def diff_snapshots(old: dict[str, object], inv: Inventory) -> Diff:
    """Diff a loaded snapshot against a fresh inventory."""
    return diff_snapshot_dicts(old, build_snapshot(inv))


def render_diff_text(diff: Diff, snapshot_hash: str = "") -> str:
    """Plain text diff, the kind I would paste into a note."""
    s = diff.summary()
    lines = [
        "Snapshot diff: "
        f"{s['added']} added, {s['removed']} removed, "
        f"{s['changed']} changed, {s['unchanged']} unchanged."
    ]
    if snapshot_hash:
        lines.append(f"Snapshot hash: {snapshot_hash}")
    if not diff.has_changes():
        lines.append("Nothing changed since the snapshot.")
        return "\n".join(lines) + "\n"
    for c in diff.added:
        detail = c.after.get("url") or c.after.get("command") or c.after.get("description") or ""
        lines.append(f"+ {c.kind[:-1]} added: {c.key}" + (f" ({detail})" if detail else ""))
    for c in diff.removed:
        lines.append(f"- {c.kind[:-1]} removed: {c.key}")
    for c in diff.changed:
        fields = ", ".join(c.fields) if c.fields else "hash"
        lines.append(f"~ {c.kind[:-1]} changed: {c.key} (fields: {fields})")
        for name in c.fields:
            lines.append(f"    {name}: {c.before.get(name)!r} -> {c.after.get(name)!r}")
        if "hash" not in c.fields:
            lines.append(
                f"    trust hash: {str(c.before.get('hash', ''))[:12]}"
                f" -> {str(c.after.get('hash', ''))[:12]}"
            )
    return "\n".join(lines) + "\n"
