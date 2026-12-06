"""MCP server (stdio). Same core API as the UI and CLI; every tool takes the project file path.

claude mcp add pro-pog-maker -- <python> -m pro_pog_maker.agent.mcp_server
Tools live in agent/tools/ by domain; this module only builds the server.
"""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from .tools import (register_collaboration_tools, register_edit_tools, register_music_tools,
                    register_project_tools, register_publish_tools, register_window_tools)


# Ported from conneroisu/vfx-mcp@1f52aff src/vfx_mcp/core/server.py::create_mcp_server (MIT)
def create_mcp_server() -> MCPServer:
    server = MCPServer("pro-pog-maker")
    register_project_tools(server)
    register_music_tools(server)
    register_edit_tools(server)
    register_collaboration_tools(server)
    register_publish_tools(server)
    register_window_tools(server)
    return server


mcp = create_mcp_server()


def main():
    mcp.run()


if __name__ == "__main__":
    main()
