"""Input checks for MCP tool arguments: agents pass paths and numbers as text, so reject bad ones early."""
from __future__ import annotations

import functools
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

# Failures an agent can act on (missing file, locked path, bad value, failed render). The SDK shows the model
# only "Error executing tool <name>" for any other exception, so these are re-raised as ToolError with the message.
ANTICIPATED_ERRORS = (FileNotFoundError, NotADirectoryError, PermissionError, KeyError, ValueError, RuntimeError)


def report_errors_to_agent(tool: Callable) -> Callable:
    @functools.wraps(tool)
    def wrapper(*args, **kwargs):
        try:
            return tool(*args, **kwargs)
        except ANTICIPATED_ERRORS as error:
            raise ToolError(f"{type(error).__name__}: {error}") from error
    return wrapper


def agent_tool(mcp: MCPServer) -> Callable[[Callable], Callable]:
    """Decorator: register a tool whose anticipated failures reach the agent as readable messages."""
    return lambda tool: mcp.tool()(report_errors_to_agent(tool))


# Ported from conneroisu/vfx-mcp@1f52aff src/vfx_mcp/core/validation.py::validate_range (MIT)
def validate_range(value: float, min_value: float, max_value: float, name: str) -> None:
    if not min_value <= value <= max_value:
        raise ValueError(f"{name} must be between {min_value} and {max_value}")


# Ported from conneroisu/vfx-mcp@1f52aff src/vfx_mcp/core/validation.py::validate_file_path (MIT)
def validate_file_path(file_path: str) -> Path:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    if not path.is_file():
        raise ValueError(f"Path is not a file: {file_path}")
    return path


def validate_directory(directory: str) -> Path:
    path = Path(directory)
    if not path.is_dir():
        raise NotADirectoryError(f"Folder not found: {directory}")
    return path


def validate_web_url(url: str) -> str:
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError(f"Expected an http(s) URL, got: {url}")
    return url
