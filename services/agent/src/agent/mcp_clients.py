"""Thin async wrappers over MCP streamable-http clients.

We keep each call isolated (open → call → close) for simplicity and
resilience: a flaky MCP server can't poison a long-lived session.
If a user needs persistence, we expose `open_session()` too.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, AsyncIterator

try:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client
except ImportError:  # pragma: no cover — only needed for live runs
    ClientSession = None  # type: ignore[assignment,misc]
    streamablehttp_client = None  # type: ignore[assignment]


@dataclass
class MCPEndpoint:
    name: str
    url: str


@asynccontextmanager
async def _session(url: str) -> AsyncIterator[Any]:
    if streamablehttp_client is None or ClientSession is None:
        raise RuntimeError("mcp SDK not installed")
    async with streamablehttp_client(url) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


class MCPHub:
    """Holds N endpoints and routes tool calls to the owning server."""

    def __init__(self, endpoints: list[MCPEndpoint]) -> None:
        self.endpoints = {e.name: e for e in endpoints}
        self._tool_owner: dict[str, str] = {}

    @classmethod
    def from_env(cls) -> "MCPHub":
        usd = os.environ.get("USD_MCP_URL", "http://usd-mcp:8001/mcp")
        blender = os.environ.get("BLENDER_MCP_URL", "http://blender-mcp:8002/mcp")
        return cls(
            [
                MCPEndpoint("usd", usd),
                MCPEndpoint("blender", blender),
            ]
        )

    async def list_tools(self) -> list[dict[str, Any]]:
        """Return the merged tool list from all endpoints (anthropic shape)."""
        out: list[dict[str, Any]] = []
        for ep in self.endpoints.values():
            try:
                async with _session(ep.url) as session:
                    resp = await session.list_tools()
                    for tool in getattr(resp, "tools", []) or []:
                        name = getattr(tool, "name", None) or tool["name"]  # type: ignore[index]
                        description = getattr(tool, "description", "") or ""
                        schema = getattr(tool, "inputSchema", None) or {"type": "object", "properties": {}}
                        self._tool_owner[name] = ep.name
                        out.append(
                            {
                                "name": name,
                                "description": description,
                                "input_schema": schema,
                                "_endpoint": ep.name,
                            }
                        )
            except Exception as exc:  # noqa: BLE001
                out.append(
                    {
                        "name": f"__{ep.name}_unavailable",
                        "description": f"{ep.name} unreachable: {exc}",
                        "input_schema": {"type": "object", "properties": {}},
                        "_endpoint": ep.name,
                        "_error": str(exc),
                    }
                )
        return out

    async def call(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        owner = self._tool_owner.get(tool_name)
        if owner is None:
            owner = await self._discover(tool_name)
        ep = self.endpoints[owner]
        async with _session(ep.url) as session:
            result = await session.call_tool(tool_name, arguments)
            return _unwrap(result)

    async def _discover(self, tool_name: str) -> str:
        await self.list_tools()
        owner = self._tool_owner.get(tool_name)
        if owner is None:
            raise KeyError(f"Tool not found in any endpoint: {tool_name}")
        return owner


def _unwrap(result: Any) -> Any:
    """Flatten an mcp CallToolResult into plain Python."""
    content = getattr(result, "content", None)
    if content is None:
        return result
    parts: list[Any] = []
    for block in content:
        text = getattr(block, "text", None)
        if text is not None:
            parts.append(text)
            continue
        data = getattr(block, "data", None)
        if data is not None:
            parts.append(data)
            continue
        parts.append(str(block))
    if len(parts) == 1:
        return parts[0]
    return parts
