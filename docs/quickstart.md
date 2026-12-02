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
