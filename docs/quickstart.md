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
