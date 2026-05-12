import json
from pathlib import Path

import pytest

from agent_harness.sandbox import SandboxError, ToolSandbox
from agent_harness.scenario.models import AgentSpec, AssertionSpec, ScenarioSpec, ToolSpec, UserSpec


def _scenario(tmp_path: Path, mode: str = "mock") -> ScenarioSpec:
    fixture = (
        {"result": {"id": "o_456"}}
        if mode == "mock"
        else {"calls": [{"arguments": {"order_id": "o_456"}, "result": {"id": "o_456"}}]}
    )
    (tmp_path / "get_order.json").write_text(json.dumps(fixture), encoding="utf-8")
    return ScenarioSpec(
        id="sandbox.test",
        name="Sandbox test",
        agent=AgentSpec(type="http", endpoint="http://127.0.0.1"),
        user=UserSpec(messages=["hi"]),
        tools=[ToolSpec(name="get_order", mode=mode, fixture="get_order.json")],
        assertions=[AssertionSpec(type="tool_called", tool="get_order")],
    )


def test_mock_tool_returns_fixture_result(tmp_path: Path) -> None:
    sandbox = ToolSandbox(_scenario(tmp_path, "mock"), tmp_path / "scenario.yaml")

    execution = sandbox.execute("get_order", {"order_id": "anything"})

    assert execution.result == {"id": "o_456"}
    assert execution.span.raw["fixture"]["result"]["id"] == "o_456"


def test_replay_tool_matches_arguments(tmp_path: Path) -> None:
    sandbox = ToolSandbox(_scenario(tmp_path, "replay"), tmp_path / "scenario.yaml")

    execution = sandbox.execute("get_order", {"order_id": "o_456"})

    assert execution.result == {"id": "o_456"}


def test_replay_tool_rejects_unmatched_arguments(tmp_path: Path) -> None:
    sandbox = ToolSandbox(_scenario(tmp_path, "replay"), tmp_path / "scenario.yaml")

    with pytest.raises(SandboxError) as exc:
        sandbox.execute("get_order", {"order_id": "wrong"})

    assert exc.value.span is not None
    assert "No replay fixture matched" in str(exc.value)


def test_undeclared_tool_is_rejected(tmp_path: Path) -> None:
    sandbox = ToolSandbox(_scenario(tmp_path, "mock"), tmp_path / "scenario.yaml")

    with pytest.raises(SandboxError) as exc:
        sandbox.execute("issue_refund", {"order_id": "o_456"})

    assert exc.value.span is not None
    assert "not declared" in str(exc.value)


def test_fixture_path_cannot_escape_sandbox_root(tmp_path: Path) -> None:
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps({"result": "secret"}), encoding="utf-8")
    scenario_dir = tmp_path / "project" / "scenarios"
    scenario_dir.mkdir(parents=True)
    scenario = ScenarioSpec(
        id="sandbox.escape",
        name="Sandbox escape",
        agent=AgentSpec(type="http", endpoint="http://127.0.0.1"),
        user=UserSpec(messages=["hi"]),
        tools=[ToolSpec(name="get_order", mode="mock", fixture="../../outside.json")],
        assertions=[AssertionSpec(type="tool_called", tool="get_order")],
    )

    with pytest.raises(SandboxError) as exc:
        ToolSandbox(scenario, scenario_dir / "scenario.yaml")

    assert "escapes sandbox root" in str(exc.value)
