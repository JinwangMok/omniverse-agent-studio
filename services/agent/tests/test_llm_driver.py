"""ClaudeDriver tool-use loop — uses a fake anthropic client."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from agent.llm import ClaudeDriver, ToolSchema


@dataclass
class _Block:
    type: str
    text: str = ""
    id: str = ""
    name: str = ""
    input: dict[str, Any] | None = None


@dataclass
class _Response:
    stop_reason: str
    content: list[_Block]


class FakeMessages:
    def __init__(self, scripted: list[_Response]):
        self._scripted = list(scripted)
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> _Response:
        self.calls.append(kwargs)
        if not self._scripted:
            raise RuntimeError("fake client exhausted")
        return self._scripted.pop(0)


class FakeClient:
    def __init__(self, scripted: list[_Response]):
        self.messages = FakeMessages(scripted)


@pytest.mark.asyncio
async def test_driver_end_turn_no_tool_call():
    scripted = [_Response(stop_reason="end_turn", content=[_Block(type="text", text="hi there")])]
    client = FakeClient(scripted)

    async def never(name, args):  # noqa: ARG001
        raise AssertionError("should not be called")

    driver = ClaudeDriver(
        tools=[ToolSchema("t", "desc", {"type": "object", "properties": {}})],
        tool_executor=never,
        system_prompt="sp",
        client=client,
    )
    result = await driver.run("hello")
    assert result.text == "hi there"
    assert result.turns == 1
    assert result.stop_reason == "end_turn"


@pytest.mark.asyncio
async def test_driver_tool_use_then_final():
    scripted = [
        _Response(
            stop_reason="tool_use",
            content=[
                _Block(type="text", text="calling tool"),
                _Block(type="tool_use", id="u1", name="create_stage", input={"stage_path": "/s.usda"}),
            ],
        ),
        _Response(stop_reason="end_turn", content=[_Block(type="text", text="created")]),
    ]
    client = FakeClient(scripted)

    calls = []

    async def exe(name, args):
        calls.append((name, args))
        return "Created stage: /s.usda"

    driver = ClaudeDriver(
        tools=[ToolSchema("create_stage", "d", {"type": "object", "properties": {}})],
        tool_executor=exe,
        system_prompt="sp",
        client=client,
    )
    result = await driver.run("build me a stage")
    assert result.text == "created"
    assert result.turns == 2
    assert calls == [("create_stage", {"stage_path": "/s.usda"})]
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0]["name"] == "create_stage"
    assert result.tool_calls[0]["error"] is False


@pytest.mark.asyncio
async def test_driver_tool_error_reported_but_loop_continues():
    scripted = [
        _Response(
            stop_reason="tool_use",
            content=[_Block(type="tool_use", id="u1", name="bad", input={})],
        ),
        _Response(stop_reason="end_turn", content=[_Block(type="text", text="recovered")]),
    ]
    client = FakeClient(scripted)

    async def exe(name, args):  # noqa: ARG001
        raise ValueError("boom")

    driver = ClaudeDriver(
        tools=[ToolSchema("bad", "d", {"type": "object", "properties": {}})],
        tool_executor=exe,
        system_prompt="sp",
        client=client,
    )
    result = await driver.run("go")
    assert result.text == "recovered"
    assert result.tool_calls[0]["error"] is True
    assert "boom" in str(result.tool_calls[0]["result"])


@pytest.mark.asyncio
async def test_driver_respects_max_tool_turns():
    # Infinite tool-use loop — driver should stop at max_tool_turns.
    def tool_use_resp():
        return _Response(
            stop_reason="tool_use",
            content=[_Block(type="tool_use", id="x", name="t", input={})],
        )

    scripted = [tool_use_resp() for _ in range(10)]
    client = FakeClient(scripted)

    async def exe(name, args):  # noqa: ARG001
        return "ok"

    driver = ClaudeDriver(
        tools=[ToolSchema("t", "d", {"type": "object", "properties": {}})],
        tool_executor=exe,
        system_prompt="sp",
        client=client,
        max_tool_turns=3,
    )
    result = await driver.run("go")
    assert result.turns == 3
    assert len(result.tool_calls) == 3


@pytest.mark.asyncio
async def test_driver_emits_events():
    scripted = [
        _Response(
            stop_reason="tool_use",
            content=[_Block(type="tool_use", id="u1", name="t", input={"x": 1})],
        ),
        _Response(stop_reason="end_turn", content=[_Block(type="text", text="done")]),
    ]
    client = FakeClient(scripted)
    events = []

    async def cb(ev):
        events.append(ev)

    async def exe(name, args):
        return {"ok": True}

    driver = ClaudeDriver(
        tools=[ToolSchema("t", "d", {"type": "object", "properties": {}})],
        tool_executor=exe,
        system_prompt="sp",
        client=client,
        event_callback=cb,
    )
    await driver.run("go")
    kinds = [e["type"] for e in events]
    assert "tool_call" in kinds
    assert "tool_result" in kinds
