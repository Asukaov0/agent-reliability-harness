from pathlib import Path

import pytest
import yaml

from agent_harness.scenario import ScenarioLoadError, load_scenario


def test_load_valid_example_scenario() -> None:
    path = Path("examples/support_agent/scenarios/refund_policy.yaml")
    scenario = load_scenario(path)

    assert scenario.id == "support.refund_policy.basic"
    assert scenario.agent.type == "http"
    assert {tool.name for tool in scenario.tools} == {"get_order", "issue_refund"}


def test_rejects_invalid_tool_mode(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario.yaml"
    scenario_path.write_text(
        yaml.safe_dump(
            {
                "id": "bad",
                "name": "Bad",
                "agent": {"type": "http", "endpoint": "http://127.0.0.1"},
                "user": {"messages": ["hi"]},
                "tools": [{"name": "x", "mode": "live", "fixture": "x.json"}],
                "assertions": [{"type": "final_contains", "value": "ok"}],
                "budgets": {},
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ScenarioLoadError):
        load_scenario(scenario_path)


def test_rejects_missing_required_assertion_fields(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario.yaml"
    scenario_path.write_text(
        yaml.safe_dump(
            {
                "id": "bad",
                "name": "Bad",
                "agent": {"type": "http", "endpoint": "http://127.0.0.1"},
                "user": {"messages": ["hi"]},
                "tools": [{"name": "x", "mode": "mock", "fixture": "x.json"}],
                "assertions": [{"type": "tool_args_match", "tool": "x"}],
                "budgets": {},
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ScenarioLoadError):
        load_scenario(scenario_path)


def test_rejects_non_numeric_budget_assertion_value(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario.yaml"
    scenario_path.write_text(
        yaml.safe_dump(
            {
                "id": "bad",
                "name": "Bad",
                "agent": {"type": "http", "endpoint": "http://127.0.0.1"},
                "user": {"messages": ["hi"]},
                "tools": [],
                "assertions": [{"type": "max_latency_ms", "value": "fast"}],
                "budgets": {},
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ScenarioLoadError):
        load_scenario(scenario_path)


def test_allows_tool_free_scenario(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario.yaml"
    scenario_path.write_text(
        yaml.safe_dump(
            {
                "id": "tool.free",
                "name": "Tool free",
                "agent": {"type": "http", "endpoint": "http://127.0.0.1"},
                "user": {"messages": ["hi"]},
                "tools": [],
                "assertions": [{"type": "final_contains", "value": "ok"}],
                "budgets": {},
            }
        ),
        encoding="utf-8",
    )

    scenario = load_scenario(scenario_path)

    assert scenario.tools == []


def test_rejects_assertion_for_undeclared_tool(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario.yaml"
    scenario_path.write_text(
        yaml.safe_dump(
            {
                "id": "bad.tool.ref",
                "name": "Bad tool ref",
                "agent": {"type": "http", "endpoint": "http://127.0.0.1"},
                "user": {"messages": ["hi"]},
                "tools": [],
                "assertions": [{"type": "tool_called", "tool": "missing_tool"}],
                "budgets": {},
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ScenarioLoadError):
        load_scenario(scenario_path)
