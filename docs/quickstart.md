# Quickstart

Install from the repo root:

```bash
pip install -e .
```

Scan your own machine and write one local page:

```bash
mcp-trust-console --out inventory.html
```

Open `inventory.html` in a browser. That is the whole flow. Add
`--project /path/to/repo` to include project-local configs, or
`--format json --out inventory.json` for a machine-readable report.

Everything is read-only and local. No network calls, no uploads, and
no writes to any config file. See `docs/inventory.md` for exactly
which locations are checked and `docs/limitations.md` for what this
slice does not do yet.

## Snapshot today, diff next week

```bash
mcp-trust-console --out inventory.html --snapshot-out snapshot.json
mcp-trust-console --out inventory.html --diff-against snapshot.json
```

The diff run exits 1 when anything changed. See
`docs/snapshot-diff.md` for the format and its limits.

## Flag what worries you

```bash
mcp-trust-console --out inventory.html --checks
```

This prints the trust flags (remote endpoints, pre-approved hooks,
stale trust hashes), each with the config file and line it came
from, and exits 1 when any flag is found. See
`docs/trust-checks.md` for the full list and how hashes compare.

## Run recorded calls against a policy

```bash
mcp-trust-console --gate --policy examples/policy-gate/policy.json --calls examples/policy-gate/tool-calls.json
```

This is a dry run: it loads a policy in the agent-policy-kit
format, runs a recorded set of tool calls against it, and prints
allow, deny, or confirm for each call with the deciding rule
named. Nothing is executed. See `docs/policy-gate.md` for the
policy format and the limits of this view.

## Replay an incident

```bash
mcp-trust-console --replay --before examples/replay/before.json --after examples/replay/after.json --receipts examples/replay/receipts.jsonl --receipt-key demo-replay-key-not-a-real-secret-0123456789 --out replay.html
```

This loads a snapshot pair and a decision receipt log and builds
a step-through page: what changed, and what the policy allowed,
in order. Signed receipts verify when you pass the receipt key.
See `docs/replay.md` for the ordering rules and the limits.

## Open an mcp-audit report

```bash
mcp-trust-console --audit-report report.json --out audit.html
```

This reads an mcp-audit report in JSON or SARIF form and renders
its findings next to the config entries they match in the
current inventory. It exits 1 when the report holds any
critical or high finding. See `docs/audit-report.md` for how
matching works and what it cannot know.
