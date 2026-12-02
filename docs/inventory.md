# What the inventory checks

User-level locations, relative to your home directory:

- Claude Code: `.claude/settings.json`, `.claude.json`, skills in `.claude/skills`
- Codex: `.codex/config.toml`, skills in `.codex/skills`
- Cursor: `.cursor/mcp.json`
- Windsurf: `.codeium/windsurf/mcp_config.json`

With `--project`, project-local `.claude/settings.json` and
`.cursor/mcp.json` are checked too.

For each file found, the inventory lists MCP servers (name, transport,
endpoint or command, source file), hooks (event, command, source
file), and skills (name, description, source file). A file that fails
to parse is listed under parse problems with the reason. A missing
file is counted as not present, which is the normal case for tools
you do not use.
