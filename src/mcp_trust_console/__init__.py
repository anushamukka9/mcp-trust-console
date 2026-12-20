"""Read-only inventory of agent configs on your own machine."""

from mcp_trust_console.checks import Finding, hook_content_hash, run_checks
from mcp_trust_console.gate import GateReport, Policy, load_calls, load_policy, run_gate
from mcp_trust_console.inventory import Inventory, scan_inventory
from mcp_trust_console.replay import Receipt, Replay, build_replay, load_receipts, verify_receipt
from mcp_trust_console.snapshot import build_snapshot, diff_snapshots

__version__ = "0.5.0"
__all__ = [
    "Finding",
    "GateReport",
    "Inventory",
    "Policy",
    "Receipt",
    "Replay",
    "__version__",
    "build_replay",
    "build_snapshot",
    "diff_snapshots",
    "hook_content_hash",
    "load_calls",
    "load_policy",
    "load_receipts",
    "run_checks",
    "run_gate",
    "scan_inventory",
    "verify_receipt",
]
