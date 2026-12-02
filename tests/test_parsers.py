import json

from mcp_trust_console.parsers import parse_json_config, parse_toml_config


def test_json_mcp_servers_and_hooks():
    text = json.dumps(
        {
            "mcpServers": {
                "files": {"command": "npx", "args": ["-y", "fs-server"]},
                "remote": {"url": "https://example.com/mcp"},
            },
            "hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": "echo hi"}]}]},
        }
    )
    parsed = parse_json_config(text, "Claude Code", "cfg.json")
    assert [s.name for s in parsed.servers] == ["files", "remote"]
    assert parsed.servers[0].transport == "stdio"
    assert parsed.servers[1].transport == "http"
    assert len(parsed.hooks) == 1
    assert parsed.hooks[0].event == "PreToolUse"


def test_json_invalid_reports_error_not_crash():
    parsed = parse_json_config("{nope", "Cursor", "bad.json")
    assert parsed.servers == []
    assert len(parsed.errors) == 1


def test_toml_codex_servers():
    text = '[mcp_servers.docs]\ncommand = "uvx"\nargs = ["docs-mcp"]\n'
    parsed = parse_toml_config(text, "Codex", "config.toml")
    assert len(parsed.servers) == 1
    assert parsed.servers[0].name == "docs"
    assert parsed.servers[0].command == "uvx"
