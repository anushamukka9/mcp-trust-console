# Honest limitations

- This is an inventory plus a diff, not a verdict. Slice 1 lists
  what is there, slice 2 shows what changed since a snapshot.
  Flagging remote endpoints and hook trust is slice 3, on purpose:
  I wanted the plain list and the plain diff first, checked by eye,
  before any scoring. Snapshot limits are in docs/snapshot-diff.md.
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
- Nothing here proves a server is safe. It proves what your configs
  say, which is the question I could not answer quickly by hand.
