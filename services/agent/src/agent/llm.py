"""Claude tool-use driver.

Runs a bounded tool-use loop against anthropic.AsyncAnthropic:
 1. Build a messages.create() call with available MCP tools.
 2. If stop_reason=="tool_use", dispatch each tool_use block to the
    provided executor, append tool_result blocks to the assistant/user
    exchange, and recurse — up to MAX_TOOL_TURNS.
 3. Stop when stop_reason=="end_turn" or max turns reached.

This keeps orchestration logic out of main.py and lets tests replace
the client with a mock.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Iterable

try:
    from anthropic import AsyncAnthropic
except ImportError:  # pragma: no cover — only needed for live runs
    AsyncAnthropic = None  # type: ignore[assignment,misc]


MAX_TOOL_TURNS = 20
DEFAULT_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")


ToolExecutor = Callable[[str, dict[str, Any]], Awaitable[Any]]
EventCallback = Callable[[dict[str, Any]], Awaitable[None]]


@dataclass
class ToolSchema:
    name: str
    description: str
    input_schema: dict[str, Any]

    def to_anthropic(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


@dataclass
class DriverResult:
    text: str
    turns: int
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    stop_reason: str = ""


class ClaudeDriver:
    """Bounded tool-use loop over anthropic.AsyncAnthropic."""

    def __init__(
        self,
        *,
        tools: Iterable[ToolSchema],
        tool_executor: ToolExecutor,
        system_prompt: str,
        model: str | None = None,
        api_key: str | None = None,
        max_tokens: int = 4096,
        max_tool_turns: int = MAX_TOOL_TURNS,
        event_callback: EventCallback | None = None,
        client: Any | None = None,
    ) -> None:
        self.tools = [t.to_anthropic() for t in tools]
        self.tool_executor = tool_executor
        self.system_prompt = system_prompt
        self.model = model or DEFAULT_MODEL
        self.max_tokens = max_tokens
        self.max_tool_turns = max_tool_turns
        self.event_callback = event_callback

        if client is not None:
            self.client = client
        else:
            if AsyncAnthropic is None:
                raise RuntimeError("anthropic SDK not installed")
            self.client = AsyncAnthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))

    async def _emit(self, event: dict[str, Any]) -> None:
        if self.event_callback is not None:
            await self.event_callback(event)

    async def run(self, user_message: str, history: list[dict[str, Any]] | None = None) -> DriverResult:
        messages: list[dict[str, Any]] = list(history or [])
        messages.append({"role": "user", "content": user_message})

        tool_calls: list[dict[str, Any]] = []
        final_text = ""
        stop_reason = ""

        for turn in range(self.max_tool_turns):
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=self.system_prompt,
                tools=self.tools,
                messages=messages,
            )

            stop_reason = getattr(response, "stop_reason", "") or ""
            blocks = list(getattr(response, "content", []) or [])

            assistant_content: list[dict[str, Any]] = []
            tool_uses: list[dict[str, Any]] = []
            text_parts: list[str] = []

            for block in blocks:
                btype = getattr(block, "type", None)
                if btype == "text":
                    text = getattr(block, "text", "") or ""
                    text_parts.append(text)
                    assistant_content.append({"type": "text", "text": text})
                elif btype == "tool_use":
                    tu = {
                        "type": "tool_use",
                        "id": getattr(block, "id", ""),
                        "name": getattr(block, "name", ""),
                        "input": getattr(block, "input", {}) or {},
                    }
                    assistant_content.append(tu)
                    tool_uses.append(tu)

            if assistant_content:
                messages.append({"role": "assistant", "content": assistant_content})

            if text_parts:
                final_text = "\n".join(p for p in text_parts if p)

            if stop_reason != "tool_use" or not tool_uses:
                break

            tool_results: list[dict[str, Any]] = []
            for tu in tool_uses:
                name = tu["name"]
                args = tu["input"]
                await self._emit({"type": "tool_call", "name": name, "input": args})
                try:
                    result = await self.tool_executor(name, args)
                    is_error = False
                except Exception as exc:  # noqa: BLE001
                    result = f"Tool error: {exc}"
                    is_error = True

                tool_calls.append({"name": name, "input": args, "result": result, "error": is_error})
                await self._emit({"type": "tool_result", "name": name, "result": result, "error": is_error})

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tu["id"],
                        "content": _stringify(result),
                        "is_error": is_error,
                    }
                )

            messages.append({"role": "user", "content": tool_results})
        else:
            turn = self.max_tool_turns - 1

        return DriverResult(
            text=final_text,
            turns=turn + 1,
            tool_calls=tool_calls,
            stop_reason=stop_reason,
        )


def _stringify(value: Any) -> str:
    if isinstance(value, str):
        return value
    try:
        import json

        return json.dumps(value, default=str)
    except Exception:  # noqa: BLE001
        return str(value)
