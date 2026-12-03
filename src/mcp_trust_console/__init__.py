"""Read-only inventory of agent configs on your own machine."""

from mcp_trust_console.inventory import Inventory, scan_inventory
from mcp_trust_console.snapshot import build_snapshot, diff_snapshots

__version__ = "0.2.0"
__all__ = [
    "Inventory",
    "__version__",
    "build_snapshot",
    "diff_snapshots",
    "scan_inventory",
]
