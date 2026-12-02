import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mcp_trust_console.benchmark import run  # noqa: E402

if __name__ == "__main__":
    print(run())
