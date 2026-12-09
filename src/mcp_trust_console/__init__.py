"""Read-only inventory of agent configs on your own machine."""

from mcp_trust_console.checks import Finding, hook_content_hash, run_checks
from mcp_trust_console.gate import GateReport, Policy, load_calls, load_policy, run_gate
from mcp_trust_console.inventory import Inventory, scan_inventory
from mcp_trust_console.snapshot import build_snapshot, diff_snapshots

__version__ = "0.4.0"
__all__ = [
    "Finding",
    "GateReport",
    "Inventory",
    "Policy",
    "__version__",
    "build_snapshot",
    "diff_snapshots",
    "hook_content_hash",
    "load_calls",
    "load_policy",
    "run_checks",
    "run_gate",
    "scan_inventory",
]
