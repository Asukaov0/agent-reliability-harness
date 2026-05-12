"""Declared mock/replay tool sandbox.

The sandbox only handles tools explicitly listed in ScenarioSpec. It does not
attempt to snapshot filesystems, dataframes, databases, vector stores, or other
stateful systems in v0.1. Those can be represented as recorded external effects
or implemented later as explicit adapters.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent_harness.scenario.models import ScenarioSpec, ToolSpec
from agent_harness.trace.models import SpanMetrics, TraceSpan, utc_now


class SandboxError(RuntimeError):
    """Raised when a tool call cannot be safely served by the declared sandbox."""

    def __init__(self, message: str, span: TraceSpan | None = None):
        super().__init__(message)
        self.span = span


@dataclass(frozen=True)
class ToolExecution:
    name: str
    arguments: dict[str, Any]
    result: Any
    span: TraceSpan


class ToolSandbox:
    def __init__(self, scenario: ScenarioSpec, scenario_path: str | Path):
        self._scenario = scenario
        self._scenario_path = Path(scenario_path).resolve()
        self._base_dir = self._scenario_path.parent
        self._sandbox_root = _infer_sandbox_root(self._scenario_path)
        self._tools: dict[str, ToolSpec] = {tool.name: tool for tool in scenario.tools}
        self._fixtures: dict[str, Any] = {}
        for tool in scenario.tools:
            self._fixtures[tool.name] = self._load_fixture(tool)

    def available_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": tool.name,
                "mode": tool.mode,
                "description": tool.description or "",
            }
            for tool in self._scenario.tools
        ]

    def execute(
        self, name: str, arguments: dict[str, Any] | None, parent_id: str | None = None
    ) -> ToolExecution:
        arguments = arguments or {}
        started_at = utc_now()
        tool = self._tools.get(name)
        if tool is None:
            span = TraceSpan(
                parent_id=parent_id,
                type="tool_call",
                name=name,
                input={"arguments": arguments},
                error=f"Tool '{name}' is not declared in this scenario",
                started_at=started_at,
                ended_at=utc_now(),
            )
            raise SandboxError(span.error or "undeclared tool", span=span)

        fixture = self._fixtures[name]
        try:
            result = self._resolve_result(tool, fixture, arguments)
            error = None
        except SandboxError as exc:
            result = None
            error = str(exc)

        span = TraceSpan(
            parent_id=parent_id,
            type="tool_call",
            name=name,
            input={"arguments": arguments},
            output={"result": result} if error is None else {},
            error=error,
            metrics=SpanMetrics(latency_ms=0.0, cost_usd=0.0),
            attributes={"mode": tool.mode, "fixture": tool.fixture},
            raw={"fixture": fixture},
            started_at=started_at,
            ended_at=utc_now(),
        )

        if error is not None:
            raise SandboxError(error, span=span)

        return ToolExecution(name=name, arguments=arguments, result=result, span=span)

    def _load_fixture(self, tool: ToolSpec) -> Any:
        fixture_path = (self._base_dir / tool.fixture).resolve()
        if not fixture_path.is_relative_to(self._sandbox_root):
            raise SandboxError(
                f"Fixture for tool '{tool.name}' escapes sandbox root: {fixture_path}"
            )
        try:
            with fixture_path.open("r", encoding="utf-8") as handle:
                return json.load(handle)
        except OSError as exc:
            raise SandboxError(
                f"Could not read fixture for tool '{tool.name}': {fixture_path}"
            ) from exc
        except json.JSONDecodeError as exc:
            raise SandboxError(
                f"Fixture for tool '{tool.name}' is not valid JSON: {fixture_path}"
            ) from exc

    def _resolve_result(self, tool: ToolSpec, fixture: Any, arguments: dict[str, Any]) -> Any:
        if tool.mode == "mock":
            if isinstance(fixture, dict) and "result" in fixture:
                return fixture["result"]
            if isinstance(fixture, dict) and "returns" in fixture:
                return fixture["returns"]
            return fixture

        if not isinstance(fixture, dict) or not isinstance(fixture.get("calls"), list):
            raise SandboxError(f"Replay fixture for tool '{tool.name}' must contain a calls list")

        for call in fixture["calls"]:
            if not isinstance(call, dict):
                continue
            if call.get("arguments", {}) == arguments:
                if "result" in call:
                    return call["result"]
                if "returns" in call:
                    return call["returns"]
                return None

        raise SandboxError(
            f"No replay fixture matched tool '{tool.name}' with arguments {arguments!r}"
        )


def _infer_sandbox_root(scenario_path: Path) -> Path:
    scenario_dir = scenario_path.parent
    if scenario_dir.name == "scenarios":
        return scenario_dir.parent
    return scenario_dir
