# mcp-trust-console

**What have agents and tools written into my machine, and can I see it all in one place?**

A local-first, read-only inventory of your agent configs: every MCP server, hook, and skill that Claude Code, Codex, Cursor, and Windsurf know about, shown in a single local web page. Nothing uploaded, nothing modified.

## Why this exists

In November 2026 a desktop app update made the rounds for the wrong reason: it silently edited Claude Code and Codex config files, registered a remote MCP endpoint, and pre-approved its own hook trust. Thousands of us went and diffed our config files by hand, in four different formats, in six different places.

I built the check I wanted that week. One command reads the known config locations, lists what is actually in them, and names the file each entry came from. The first slice was just the list, so you can check it with your own eyes; slice 3 adds the flags, and each one still points back at the exact config line.

## 30-second quickstart

```bash
pip install mcp-trust-console   # or: pip install -e . from a clone
mcp-trust-console --out inventory.html
open inventory.html              # any browser, fully offline
```

Sample output line: `2 servers, 1 hooks, 3 skills from 4 files. Wrote inventory.html`

Want JSON instead? `mcp-trust-console --format json --out inventory.json`

## Snapshot and diff (new in 0.2.0)

Take a hash-stamped snapshot today, then ask what changed next week:

```bash
mcp-trust-console --out inventory.html --snapshot-out snapshot.json
mcp-trust-console --out inventory.html --diff-against snapshot.json
```

The second run prints a plain diff (servers added or removed, endpoints changed, hooks added, trust hashes changed) and exits 1 when anything moved. Details and honest limits in [docs/snapshot-diff.md](docs/snapshot-diff.md).

## Trust checks (new in 0.3.0)

```bash
mcp-trust-console --out inventory.html --checks
```

Three flags, each with the risk in one sentence and the config line it came from: a server that talks to a remote endpoint (critical when it is plain HTTP, not HTTPS), a hook the config pre-approves so it runs without asking you, and a trust hash stored in the config that no longer matches the hook content it was stored for. The bundled fixtures make it concrete: a clean local config gets zero flags, and an injected config in the shape of the November story gets six. Details in [docs/trust-checks.md](docs/trust-checks.md).

## Policy gate view (new in 0.4.0)

```bash
mcp-trust-console --gate --policy examples/policy-gate/policy.json --calls examples/policy-gate/tool-calls.json
```

Load a policy in the agent-policy-kit format, run a recorded set of tool calls against it, and see allow, deny, or confirm for each call with the deciding rule named. Confirm is the pause where a human confirms before the call runs. The bundled demo runs 8 calls: 2 allow, 2 confirm, 4 deny, every one checked against its expectation. Nothing is executed and nothing is recorded. Details in [docs/policy-gate.md](docs/policy-gate.md).

## What it checks

- Claude Code: `~/.claude/settings.json`, `~/.claude.json`, `~/.claude/skills`
- Codex: `~/.codex/config.toml`, `~/.codex/skills`
- Cursor: `~/.cursor/mcp.json`
- Windsurf: `~/.codeium/windsurf/mcp_config.json`
- With `--project PATH`: project-local Claude Code and Cursor configs too

Details in [docs/inventory.md](docs/inventory.md). What it does not do yet is in [docs/limitations.md](docs/limitations.md), stated plainly.

## Benchmark

Synthetic home, one settings file with 25 MCP servers, Python 3.12 on the build machine, measured with `python -m mcp_trust_console.benchmark`:

| Workload | Result |
|---|---|
| Inventory scans per second | about 4,850 scans per second |

Scanning a few small files is mostly file IO, so treat this as a regression tripwire, not a brag. Method and caveats in [benchmarks/results.md](benchmarks/results.md).

## Roadmap

- Slice 2 (shipped in 0.2.0): snapshot a config set to a hash-stamped file and diff the next run against it
- Slice 3 (shipped in 0.3.0): flag remote endpoints, auto-approved hooks, and trust hashes that no longer match
- Slice 4 (shipped in 0.4.0): a policy gate view, run recorded tool calls against a policy and see the decision
- Slice 5: an incident replay page over snapshots and decision receipts

## The suite

This is one piece of a small open suite I maintain on agent security: llm-sentinel (prompt and output scanning), mcp-audit (MCP server auditing), agent-policy-kit (policy-as-code for agents), agent-audit (tamper-evident audit logs), and rag-canary (canary tokens for retrieval leaks). Each does one job and states its limits.

## License

MIT. See [LICENSE](LICENSE).
