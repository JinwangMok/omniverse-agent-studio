"""FastAPI application: chat endpoint, SSE events, Isaac Sim ingress."""

from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from .events import EventBus
from .llm import ClaudeDriver, ToolSchema
from .mcp_clients import MCPHub
from .system_prompt import SYSTEM_PROMPT


class ChatRequest(BaseModel):
    message: str
    history: list[dict[str, Any]] | None = None


class IsaacEvent(BaseModel):
    type: str
    payload: dict[str, Any] | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.hub = MCPHub.from_env()
    app.state.bus = EventBus()
    app.state.tools_cache = None
    app.state.tools_lock = asyncio.Lock()
    yield


app = FastAPI(title="omniverse-agent-studio agent", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


async def _get_tools(app: FastAPI) -> list[ToolSchema]:
    async with app.state.tools_lock:
        if app.state.tools_cache is None:
            raw = await app.state.hub.list_tools()
            app.state.tools_cache = [
                ToolSchema(
                    name=t["name"],
                    description=t["description"],
                    input_schema=t["input_schema"],
                )
                for t in raw
                if not t["name"].startswith("__")
            ]
        return app.state.tools_cache


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "agent",
        "usd_mcp": os.environ.get("USD_MCP_URL", "http://usd-mcp:8001/mcp"),
        "blender_mcp": os.environ.get("BLENDER_MCP_URL", "http://blender-mcp:8002/mcp"),
    }


@app.get("/tools")
async def list_tools() -> dict[str, Any]:
    try:
        raw = await app.state.hub.list_tools()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"MCP listing failed: {exc}")
    return {"tools": raw}


@app.post("/chat")
async def chat(req: ChatRequest) -> dict[str, Any]:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY not set")

    tools = await _get_tools(app)

    async def tool_executor(name: str, args: dict[str, Any]) -> Any:
        return await app.state.hub.call(name, args)

    async def emit(event: dict[str, Any]) -> None:
        await app.state.bus.publish(event)

    driver = ClaudeDriver(
        tools=tools,
        tool_executor=tool_executor,
        system_prompt=SYSTEM_PROMPT,
        event_callback=emit,
    )

    await app.state.bus.publish({"type": "chat_start", "message": req.message})
    result = await driver.run(req.message, history=req.history)
    await app.state.bus.publish({"type": "chat_end", "text": result.text, "turns": result.turns})

    return {
        "text": result.text,
        "turns": result.turns,
        "tool_calls": result.tool_calls,
        "stop_reason": result.stop_reason,
    }


@app.get("/events")
async def events(request: Request) -> EventSourceResponse:
    bus: EventBus = app.state.bus

    async def stream():
        async for payload in bus.subscribe():
            if await request.is_disconnected():
                break
            yield {"data": payload}

    return EventSourceResponse(stream())


@app.post("/isaac/event")
async def isaac_event(event: IsaacEvent) -> dict[str, Any]:
    """Ingress for Isaac Sim custom events (AppStreamer.sendMessage round-trip)."""
    await app.state.bus.publish({"source": "isaac_sim", "type": event.type, "payload": event.payload or {}})
    return {"accepted": True}
