"""FastAPI smoke tests — /health, /tools, /chat with mocked hub + driver."""

from __future__ import annotations

import os
from typing import Any

import pytest
from fastapi.testclient import TestClient

from agent import main as main_mod
from agent.llm import DriverResult
from agent.main import app


class FakeHub:
    def __init__(self):
        self.called: list[tuple[str, dict[str, Any]]] = []

    async def list_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "create_stage",
                "description": "Create a new USD stage.",
                "input_schema": {"type": "object", "properties": {"stage_path": {"type": "string"}}},
                "_endpoint": "usd",
            },
            {
                "name": "get_scene_info",
                "description": "Blender scene summary.",
                "input_schema": {"type": "object", "properties": {}},
                "_endpoint": "blender",
            },
        ]

    async def call(self, name: str, args: dict[str, Any]) -> Any:
        self.called.append((name, args))
        return f"called {name} with {args}"


@pytest.fixture(autouse=True)
def _patch(monkeypatch):
    from agent.events import EventBus

    fake_hub = FakeHub()
    monkeypatch.setattr("agent.mcp_clients.MCPHub.from_env", classmethod(lambda cls: fake_hub))

    async def fake_run(self, user_message, history=None):  # noqa: ARG001
        return DriverResult(text="ok", turns=1, tool_calls=[], stop_reason="end_turn")

    monkeypatch.setattr("agent.llm.ClaudeDriver.run", fake_run)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy")
    monkeypatch.setenv("USD_MCP_URL", "http://fake-usd/mcp")
    monkeypatch.setenv("BLENDER_MCP_URL", "http://fake-blender/mcp")

    app.state.hub = fake_hub
    app.state.bus = EventBus()
    app.state.tools_cache = None
    import asyncio

    app.state.tools_lock = asyncio.Lock()
    yield


def test_health():
    with TestClient(app) as client:
        r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["service"] == "agent"


def test_tools():
    with TestClient(app) as client:
        r = client.get("/tools")
    assert r.status_code == 200
    names = {t["name"] for t in r.json()["tools"]}
    assert "create_stage" in names
    assert "get_scene_info" in names


def test_chat():
    with TestClient(app) as client:
        r = client.post("/chat", json={"message": "make me a cube"})
    assert r.status_code == 200
    body = r.json()
    assert body["text"] == "ok"
    assert body["turns"] == 1
    assert body["stop_reason"] == "end_turn"


def test_isaac_event():
    with TestClient(app) as client:
        r = client.post("/isaac/event", json={"type": "selection_change", "payload": {"prim": "/World/Cube"}})
    assert r.status_code == 200
    assert r.json()["accepted"] is True


def test_chat_without_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with TestClient(app) as client:
        r = client.post("/chat", json={"message": "hi"})
    assert r.status_code == 500
