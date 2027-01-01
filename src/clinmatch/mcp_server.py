"""clinmatch-agenticresearch as an MCP server, so other agents and MCP clients can use its tools.

    python -m clinmatch.mcp_server

Tools are read from clinmatch-agenticresearch's own commands (clinmatch.cli); commands that serve,
send, publish or delete are not offered. See agent_mcp.py.
"""

from __future__ import annotations

from .agent_mcp import serve, tools_for

ENTRIES = ["clinmatch.cli:main"]
NAME = "clinmatch-agenticresearch"
VERSION = "0.1.0"


def main() -> None:
    serve(NAME, VERSION, ENTRIES[0], tools_for(ENTRIES))


if __name__ == "__main__":
    main()
