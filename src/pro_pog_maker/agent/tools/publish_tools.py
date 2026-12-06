"""Output: render the short and upload it (dry run and private by default)."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from ...core import api
from ..validation import agent_tool


def register_publish_tools(mcp: MCPServer) -> None:
    tool = agent_tool(mcp)

    @tool
    def render(project: str, preview: bool = False) -> dict:
        """Render the short (1080x1920 mp4; preview=true gives 540x960 fast)."""
        return {"output": api.render(api.open_project(project), preview=preview)}

    @tool
    def upload_short(project: str, privacy: str = "", publish_at: str = "", confirm_public: bool = False,
                     dry_run: bool = True) -> dict:
        """YouTube upload. Default dry_run only builds the request body. privacy defaults to private; public needs confirm_public=true from the human."""
        return api.upload_short(api.open_project(project), privacy=privacy or None, publish_at=publish_at or None,
                                confirm_public=confirm_public, dry_run=dry_run)

    @tool
    def youtube_status() -> dict:
        """YouTube connection: ready (app has its OAuth client), connected, channel_title. setup_hint says what to do when not ready."""
        return api.youtube_status()

    @tool
    def youtube_connect() -> dict:
        """Open the browser on this PC so the human picks a Google account and allows access; waits up to 5 minutes.
        Tell the human first: a browser window opens, choose your YouTube account and press Allow."""
        return api.connect_youtube(open_browser=True)
