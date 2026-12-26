# Honest limitations

- This is an inventory, a diff, and a set of flags, not a verdict.
  Slice 3 flags remote endpoints, pre-approved hooks, and stale
  trust hashes, and every flag is a prompt to look, not a score.
  A remote endpoint you chose on purpose will still be listed.
- Trust hash comparison covers two hash forms (canonical hook
  content, and the command alone, both SHA-256). A tool that hashes
  a hook some other way reads as a mismatch here even when nothing
  changed, so verify a mismatch by hand before concluding anything.
  Details in docs/trust-checks.md.
- A hook is only flagged as pre-approved when the config says so
  (an approval or trust field on the hook). A tool that pre-approves
  hooks somewhere outside these config files will not show it.
- Snapshot trust hashes cover entry content only, not the line an
  entry sits on, so moving an entry inside its file does not read
  as a change. Snapshot limits are in docs/snapshot-diff.md.
- Parsers cover the shapes these tools write today: `mcpServers`
  objects in JSON, hooks in Claude Code settings, and Codex
  `mcp_servers` tables in TOML. A new shape from a tool update will
  show up as missing entries, not as a crash. Please open an issue
  with a redacted sample if you hit one.
- The Codex TOML fallback reader on Python 3.10 covers string and
  string-array values. Exotic TOML values are read on 3.11 and up
  through tomllib.
- Skills are listed from `SKILL.md` files one level under the skills
  directory. Deeper layouts are not walked in this slice.
- The policy gate view is a dry run. It does not execute a call,
  open a network connection, or write an approval record, and it
  does not evaluate time-window rules or compose policy sets in
  this slice. For live enforcement, use agent-policy-kit itself.
  Details in docs/policy-gate.md.
- The replay places config changes just before the after
  snapshot, because a diff shows a change happened between two
  snapshots, not when it happened. Receipts carry their own
  issued times; changes do not, and the replay does not invent
  one. Receipt verification needs the receipt key and is
  HMAC-based, so it proves a signed receipt has not changed
  since signing, not that the action ran as described. Without
  a key, signed receipts read as unverified. Details in
  docs/replay.md.
- The mcp-audit report import reads a report, it does not re-run
  the audit. Matching is by manifest or target name only, because
  a report names a manifest, not a config file: a renamed server
  will read as unmatched, and two servers with the same name in
  different files match the first one found. Unmatched findings
  are shown as unmatched, never guessed. Details in
  docs/audit-report.md.
- Nothing here proves a server is safe. It proves what your configs
  say, which is the question I could not answer quickly by hand.
