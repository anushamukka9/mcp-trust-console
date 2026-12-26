# mcp-trust-console

**What have agents and tools written into my machine, and can I see it all in one place?**

A local-first, read-only inventory of your agent configs: every MCP server, hook, and skill that Claude Code, Codex, Cursor, and Windsurf know about, shown in a single local web page. Nothing uploaded, nothing modified.

## Why this exists

In November 2026 a desktop app update made the rounds for the wrong reason: it silently edited Claude Code and Codex config files, registered a remote MCP endpoint, and pre-approved its own hook trust. Thousands of us went and diffed our config files by hand, in four different formats, in six different places.

I built the check I wanted that week. One command reads the known config locations, lists what is actually in them, and names the file each entry came from. The first slice was just the list, so you can check it with your own eyes; slice 3 adds the flags, and each one still points back at the exact config line.

## What is in the current release (0.6.0)

Six pieces, each one usable on its own:

| Slice | What it does | Since |
|---|---|---|
| Inventory | Lists every MCP server, hook, and skill in your agent configs, with the file each one came from | 0.1.0 |
| Snapshot and diff | Saves a hash-stamped snapshot and shows a plain diff on the next run | 0.2.0 |
| Trust checks | Flags remote endpoints, pre-approved hooks, and trust hashes that no longer match | 0.3.0 |
| Policy gate view | Runs recorded tool calls against a policy and shows allow, deny, or confirm, with the deciding rule named | 0.4.0 |
| Incident replay | Steps through a snapshot pair and a decision receipt log in order: what changed, and what the policy allowed | 0.5.0 |
| mcp-audit report import | Opens an mcp-audit JSON or SARIF report and renders its findings next to the config entries they match | 0.6.0 |

All five slices are in, plus the mcp-audit handoff. The v0.1 launch story pulls them together at the end of December.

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

## Incident replay (new in 0.5.0)

```bash
mcp-trust-console --replay --before examples/replay/before.json --after examples/replay/after.json --receipts examples/replay/receipts.jsonl --receipt-key demo-replay-key-not-a-real-secret-0123456789 --out replay.html
```

Load a snapshot pair and a decision receipt log, and step through what changed and what the policy allowed, in order. The bundled story has 4 receipts (2 allow, 1 confirm, 1 deny) between two snapshots where a remote endpoint moved and a new hook appeared. Signed receipts verify with the receipt key; a tampered receipt fails loudly and the command exits 1. The demo key above signs only the bundled example receipts. Details in [docs/replay.md](docs/replay.md).

## mcp-audit report import (new in 0.6.0)

```bash
mcp-trust-console --audit-report report.json --out audit.html
```

Open an mcp-audit report, in JSON or SARIF form, and see its findings next to the config entries they match in your current inventory. The bundled sample reports are real mcp-audit output on its vulnerable example manifest: 20 findings (3 critical, 6 high, 6 medium, 5 low) for a server called acme-ops-server. A finding matches a server by manifest or target name; a finding that matches nothing is shown as unmatched, never guessed onto a server. The command exits 1 when the report holds any critical or high finding. Details in [docs/audit-report.md](docs/audit-report.md).

## Try it on the bundled fixtures first

Not ready to point it at your own configs? The examples run against sample configs in a throwaway folder and touch nothing real:

```bash
python examples/example_inventory.py       # scan a fake home and print the summary
python examples/example_snapshot_diff.py   # snapshot, change one endpoint, see the diff
python examples/example_trust_checks.py    # clean fixture stays quiet, injected fixture flags
python examples/example_policy_gate.py     # 8 recorded calls against a small policy
python examples/example_replay.py          # snapshot pair plus receipts, stepped through in order
python examples/example_audit_report.py    # mcp-audit JSON and SARIF reports, matched to a config
```

The injected fixture is the November story in miniature: a remote endpoint added quietly, a hook pre-approved, a trust hash left stale. Watching the checks catch it on a fixture is the fastest way to see what they will say about your own machine.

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
- Slice 5 (shipped in 0.5.0): an incident replay page over snapshots and decision receipts
- mcp-audit handoff (shipped in 0.6.0): open an mcp-audit JSON or SARIF report next to the config that produced it

## The suite

This is one piece of a small open suite I maintain on agent security: llm-sentinel (prompt and output scanning), mcp-audit (MCP server auditing), rag-canary (canary tokens for retrieval leaks), agent-policy-kit (policy-as-code for agents), agent-audit (tamper-evident audit logs), agent-scopes (short-lived scoped credentials), output-contracts (schema checks on tool outputs), ai-bom (an inventory of models, tools, and machine identities), agent-threat-model (threat models for agent systems), and agent-redteam (attack packs you can run against your own setup). Each does one job and states its limits.

## License

MIT. See [LICENSE](LICENSE).
