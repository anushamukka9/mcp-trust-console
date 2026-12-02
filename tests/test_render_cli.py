import json

from mcp_trust_console.cli import main
from mcp_trust_console.inventory import scan_inventory
from mcp_trust_console.render import render_html


def test_render_escapes_and_lists(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(
        json.dumps(
            {
                "mcpServers": {"<b>x</b>": {"url": "https://example.com/mcp"}},
            }
        )
    )
    page = render_html(scan_inventory(tmp_path), "now")
    assert "&lt;b&gt;x&lt;/b&gt;" in page
    assert "Nothing was uploaded" in page


def test_cli_writes_json(tmp_path, capsys):
    out = tmp_path / "report.json"
    code = main(["--home", str(tmp_path), "--out", str(out), "--format", "json"])
    assert code == 0
    data = json.loads(out.read_text())
    assert data["summary"]["servers"] == 0
    assert "Wrote" in capsys.readouterr().out


def test_cli_writes_html(tmp_path):
    out = tmp_path / "page.html"
    assert main(["--home", str(tmp_path), "--out", str(out)]) == 0
    assert "MCP servers" in out.read_text()
