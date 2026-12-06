"""Call the real MCP server in-process, the way an agent does (list_tools, call_tool)."""
import asyncio
import json


def call_tool(name: str, arguments: dict):
    """Returns (is_error, value): value is the tool's return value, or the error text the agent sees."""
    from mcp.client import Client

    from pro_pog_maker.agent.mcp_server import mcp

    async def call():
        async with Client(mcp) as client:
            return await client.call_tool(name, arguments)

    result = asyncio.run(call())
    if result.is_error:
        return True, " ".join(part.text for part in result.content)
    structured = result.structured_content
    if structured is not None:
        return False, structured.get("result", structured) if set(structured) == {"result"} else structured
    return False, json.loads(result.content[0].text)


def list_tool_names() -> list[str]:
    from mcp.client import Client

    from pro_pog_maker.agent.mcp_server import mcp

    async def names():
        async with Client(mcp) as client:
            return sorted(tool.name for tool in (await client.list_tools()).tools)

    return asyncio.run(names())
