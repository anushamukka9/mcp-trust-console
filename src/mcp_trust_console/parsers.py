"""Parsers for the config formats each tool writes.

JSON configs come in a few shapes: an ``mcpServers`` object (Claude
Code, Cursor, Windsurf), a top-level ``servers`` object, and Claude
Code settings with a ``hooks`` object. Codex writes TOML with
``[mcp_servers.<name>]`` tables. I parse what is there and keep the
source file on every entry, so a finding can always be traced back
to the line of config that produced it.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ServerEntry:
    name: str
    tool: str
    source: str
    transport: str = "unknown"
    command: str = ""
    url: str = ""
    args: tuple[str, ...] = ()


@dataclass
class HookEntry:
    name: str
    tool: str
    source: str
    event: str = ""
    command: str = ""


@dataclass
class SkillEntry:
    name: str
    tool: str
    source: str
    description: str = ""


@dataclass
class ParsedConfig:
    servers: list[ServerEntry] = field(default_factory=list)
    hooks: list[HookEntry] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _server_from_value(name: str, value: object, tool: str, source: str) -> ServerEntry:
    if not isinstance(value, dict):
        return ServerEntry(name=name, tool=tool, source=source)
    url = str(value.get("url") or value.get("serverUrl") or "")
    command = str(value.get("command") or "")
    raw_args = value.get("args") or []
    args = tuple(str(a) for a in raw_args) if isinstance(raw_args, list) else ()
    if url:
        transport = "http"
    elif command:
        transport = "stdio"
    else:
        transport = str(value.get("type") or "unknown")
    return ServerEntry(
        name=name,
        tool=tool,
        source=source,
        transport=transport,
        command=command,
        url=url,
        args=args,
    )


def parse_json_config(text: str, tool: str, source: str) -> ParsedConfig:
    out = ParsedConfig()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        out.errors.append(f"{source}: invalid JSON ({exc.msg})")
        return out
    if not isinstance(data, dict):
        return out
    for key in ("mcpServers", "servers", "mcp_servers"):
        block = data.get(key)
        if isinstance(block, dict):
            for name, value in sorted(block.items()):
                out.servers.append(_server_from_value(name, value, tool, source))
    hooks = data.get("hooks")
    if isinstance(hooks, dict):
        for event, entries in sorted(hooks.items()):
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if isinstance(entry, dict):
                    inner = entry.get("hooks")
                    cmds = inner if isinstance(inner, list) else [entry]
                    for cmd in cmds:
                        if isinstance(cmd, dict):
                            out.hooks.append(
                                HookEntry(
                                    name=str(cmd.get("type") or "hook"),
                                    tool=tool,
                                    source=source,
                                    event=str(event),
                                    command=str(cmd.get("command") or ""),
                                )
                            )
    return out


_TOML_TABLE = re.compile(r"^\[mcp_servers\.([^\]]+)\]\s*$")
_TOML_KV = re.compile(r'^(\w+)\s*=\s*"(.*)"\s*$')
_TOML_ARR = re.compile(r"^(\w+)\s*=\s*\[(.*)\]\s*$")
_TOML_STR = re.compile(r'"([^"]*)"')


def parse_toml_config(text: str, tool: str, source: str) -> ParsedConfig:
    """Small TOML reader for the Codex mcp_servers shape.

    Full TOML parsing needs Python 3.11 tomllib. I try that first and
    fall back to this narrow reader on 3.10, which covers the string
    and string-array values Codex writes for server entries.
    """
    try:
        import tomllib
    except ModuleNotFoundError:  # Python 3.10
        tomllib = None  # type: ignore[assignment]
    out = ParsedConfig()
    if tomllib is not None:
        try:
            data = tomllib.loads(text)
        except Exception as exc:  # malformed TOML
            out.errors.append(f"{source}: invalid TOML ({exc})")
            return out
        block = data.get("mcp_servers")
        if isinstance(block, dict):
            for name, value in sorted(block.items()):
                out.servers.append(_server_from_value(name, value, tool, source))
        return out
    current: dict[str, object] | None = None
    current_name = ""
    for raw in text.splitlines():
        line = raw.strip()
        m = _TOML_TABLE.match(line)
        if m:
            if current is not None:
                out.servers.append(_server_from_value(current_name, current, tool, source))
            current_name = m.group(1).strip('"')
            current = {}
            continue
        if line.startswith("["):
            if current is not None:
                out.servers.append(_server_from_value(current_name, current, tool, source))
                current = None
            continue
        if current is None:
            continue
        arr = _TOML_ARR.match(line)
        if arr:
            current[arr.group(1)] = _TOML_STR.findall(arr.group(2))
            continue
        kv = _TOML_KV.match(line)
        if kv:
            current[kv.group(1)] = kv.group(2)
    if current is not None:
        out.servers.append(_server_from_value(current_name, current, tool, source))
    return out


def parse_skill_file(path: Path, tool: str) -> SkillEntry:
    text = ""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")[:4000]
    except OSError:
        pass
    name = path.parent.name
    description = ""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("name:"):
            name = stripped.split(":", 1)[1].strip().strip('"') or name
        if stripped.lower().startswith("description:"):
            description = stripped.split(":", 1)[1].strip().strip('"')
    return SkillEntry(name=name, tool=tool, source=str(path), description=description)
