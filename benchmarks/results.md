# Benchmark results

Measured on the build machine (Python 3.12, local SSD) scanning a
synthetic home with one Claude Code settings file holding 25 stdio
MCP servers. Reproduce with `python -m mcp_trust_console.benchmark`.

| Workload | Result |
|---|---|
| Inventory scan, 25 servers in 1 file | see README table |

The honest read: scanning a handful of small config files is fast
enough that the number mostly measures file IO. I publish it so a
future slice that makes scanning slower shows up as a regression,
not because the absolute number is impressive.
