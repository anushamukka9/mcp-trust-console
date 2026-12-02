from mcp_trust_console.benchmark import run


def test_benchmark_smoke():
    result = run(rounds=3)
    assert result["scans_per_sec"] > 0
