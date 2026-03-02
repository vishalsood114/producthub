"""
Generates .claude/mcp_config.json for Claude Code.

This file tells Claude Code which MCP servers to start and how to
connect to each data source. It's the bridge between ProductHub's
setup wizard and Claude Code's runtime.
"""

import json
import os
from pathlib import Path

from producthub.connect.services.base import ServiceConfig


def generate_mcp_config(configs: list[ServiceConfig]) -> dict:
    """Build the complete MCP config from all active service configs."""
    mcp_servers = {}

    for config in configs:
        mcp_servers[config.name] = config.mcp_server

    return {"mcpServers": mcp_servers}


def save_mcp_config(config: dict, base_dir: str | None = None):
    """Save MCP config to .claude/mcp_config.json"""
    base = Path(base_dir) if base_dir else Path.cwd()
    config_dir = base / ".claude"
    config_dir.mkdir(exist_ok=True)

    config_path = config_dir / "mcp_config.json"
    config_path.write_text(json.dumps(config, indent=2) + "\n")
