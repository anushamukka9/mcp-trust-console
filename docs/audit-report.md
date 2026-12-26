# mcp-audit report import

The console inventories your configs. mcp-audit, the MCP server
auditor in this suite, audits one server manifest in depth. This
slice is the handoff between them: save an mcp-audit report,
then open it here, with each finding shown next to the config
entry it belongs to.

## Run it

First produce a report with mcp-audit, in JSON or SARIF form:

```bash
mcp-audit scan manifest.json --format json --out report.json
mcp-audit scan manifest.json --format sarif --out report.sarif
```

Then open it in the console:

```bash
mcp-trust-console --audit-report report.json --out audit.html
open audit.html
```

The console scans your current inventory, renders every finding
with its severity, check, target, explanation, and fix, and
prints the same list as plain text. `--format json` writes the
matched findings as data instead of a page. The bundled example
runs the sample reports in `examples/audit-report/`:

```bash
python examples/example_audit_report.py
```

Those sample reports are real mcp-audit output on its own
vulnerable example manifest: a server called acme-ops-server
with 20 findings (3 critical, 6 high, 6 medium, 5 low).

## How matching works, stated plainly

A report names a manifest and a target, like `tool:run_shell`.
It does not name a config file. A finding is matched to an
inventory server when the manifest name matches that server
name, or when the target names the server. The config file
shown for a matched finding is that server's config file.

Findings that match no server in the current inventory are
shown as unmatched. That usually means the audited server is
not in the configs scanned this run, and it is reported that
way instead of being guessed onto a nearby server.

## Formats read

- JSON: the shape mcp-audit writes with `--format json`
  (`manifest`, `summary`, `findings` with check_id, severity,
  target, title, explanation, remediation, and
  severity_rationale).
- SARIF 2.1.0: the shape mcp-audit writes with
  `--format sarif`. Severity, target, remediation, and the
  rationale are read from each result's properties, the title
  from the rule, and the manifest name from the run artifact.
  A SARIF file whose driver is not mcp-audit is refused.

Malformed reports fail with a clear error and exit code 2.
Nothing here runs mcp-audit, runs a server, or changes a
config. It reads one report file and tells you what it said.

Exit codes: 0 when the report holds no critical or high
finding, 1 when it holds at least one, 2 when the report file
is missing or malformed.
