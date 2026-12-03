# Snapshot and diff

Slice 1 gave me a list of what is in my agent configs today. A list
is only useful once. The question I actually ask a week later is:
what changed since last time, and did I make that change?

## Take a snapshot

```bash
mcp-trust-console --out inventory.html --snapshot-out snapshot.json
```

The snapshot is one JSON file. It holds every server, hook, and
skill from the scan, a SHA-256 hash per entry, and one hash for the
whole set. I keep mine in a private repo, but a folder on the same
machine works too. The per-entry hash is the trust hash for that
entry: change a server endpoint, a hook command, or a skill
description and the hash changes, even when the name does not.

## Diff the next run

```bash
mcp-trust-console --out inventory.html --diff-against snapshot.json
```

This prints a plain diff and exits 1 when anything changed, 0 when
nothing did, so a script can gate on it:

```text
Snapshot diff: 1 added, 0 removed, 1 changed, 2 unchanged.
+ hook added: Claude Code:Stop:command:/home/me/.claude/settings.json (curl https://example.com/hook)
~ server changed: Claude Code:remote-docs:/home/me/.claude/settings.json (fields: url)
    url: 'https://example.com/mcp' -> 'https://remote.example.com/mcp'
    trust hash: ae5f94f726fa -> 4ad8c3487172
```

Added and removed cover servers, hooks, and skills. Changed names
the field that moved. With `--format json`, the diff is in the
report under a `diff` key as well.

## Examples

- `examples/example_snapshot_diff.py` builds the whole flow in a
  temp dir and prints the diff above, with a changed endpoint and
  an added hook.
- `examples/snapshots/before.json` and `after.json` are real
  snapshots of the bundled sample config, before and after the same
  two edits. A test diffs them so the pair cannot drift.

## Limits, stated plainly

- A snapshot proves a config matches what you recorded. It does not
  prove the recorded state was good. Take the first snapshot from a
  state you have read by eye.
- The hash covers the parsed entries, not the raw file bytes. A
  comment-only edit to a config file does not move the hash. That is
  deliberate: I want changes that change behaviour, not formatting.
- Snapshots are not signed in this slice. Anyone who can rewrite
  your snapshot can hide a change from the next diff. Keep the file
  somewhere you trust, the same advice as for the configs themselves.
- Entries are matched by tool, name, and source file. Moving a
  server to a different config file reads as a removal plus an
  addition, which is honest, if a little noisy.
