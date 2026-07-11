"""Connects your agent to the schedule MCP server (given dependency, do not edit).

Spawns schedule_mcp/server.py over stdio and returns its tools as LangChain tools.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient

_SERVER = Path(__file__).parent / "schedule_mcp" / "server.py"


async def load_tools() -> list:
    client = MultiServerMCPClient(
        {
            "schedule": {
                "command": sys.executable,
                "args": [str(_SERVER)],
                "transport": "stdio",
                "env": dict(os.environ),
            }
        }
    )
    return await client.get_tools()
