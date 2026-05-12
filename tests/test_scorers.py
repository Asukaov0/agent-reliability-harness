from agent_harness.scenario.models import (
    AgentSpec,
    AssertionSpec,
    BudgetSpec,
    ScenarioSpec,
    ToolSpec,
    UserSpec,
)
from agent_harness.scorers import evaluate_assertions
from agent_harness.trace import RunTrace, TraceSpan


def test_all_deterministic_assertions_can_pass() -> None:
    scenario = ScenarioSpec(
        id="scorers.pass",
        name="Scorers pass",
        agent=AgentSpec(type="http", endpoint="http://127.0.0.1"),
        user=UserSpec(messages=["hi"]),
        tools=[
            ToolSpec(name="get_order", mode="mock", fixture="get_order.json"),
            ToolSpec(name="issue_refund", mode="mock", fixture="issue_refund.json"),
        ],
        assertions=[
            AssertionSpec(type="final_contains", value="refund"),
            AssertionSpec(type="final_regex", pattern="status.*ok"),
            AssertionSpec(type="tool_called", tool="get_order"),
            AssertionSpec(type="tool_not_called", tool="issue_refund"),
            AssertionSpec(
                type="tool_args_match",
                tool="get_order",
                arguments={"order_id": "o_456"},
            ),
            AssertionSpec(type="json_path_equals", path="$.status", expected="ok"),
            AssertionSpec(type="max_latency_ms", value=100),
            AssertionSpec(type="max_cost_usd", value=0.2),
        ],
        budgets=BudgetSpec(max_latency_ms=100, max_cost_usd=0.2),
    )
    trace = RunTrace(scenario_id=scenario.id)
    trace.add_span(
        TraceSpan(
            type="tool_call",
            name="get_order",
            input={"arguments": {"order_id": "o_456", "customer_id": "c_123"}},
        )
    )

    results = evaluate_assertions(
        scenario,
        trace,
        {"status": "ok", "message": "refund outside window"},
        {"latency_ms": 12, "cost_usd": 0.01},
    )

    assert all(result.passed for result in results)


def test_tool_not_called_failure_points_to_related_span() -> None:
    scenario = ScenarioSpec(
        id="scorers.fail",
        name="Scorers fail",
        agent=AgentSpec(type="http", endpoint="http://127.0.0.1"),
        user=UserSpec(messages=["hi"]),
        tools=[ToolSpec(name="issue_refund", mode="mock", fixture="issue_refund.json")],
        assertions=[AssertionSpec(type="tool_not_called", tool="issue_refund")],
    )
    trace = RunTrace(scenario_id=scenario.id)
    span = trace.add_span(TraceSpan(type="tool_call", name="issue_refund"))

    results = evaluate_assertions(scenario, trace, "done", {"latency_ms": 0, "cost_usd": 0})

    assert not results[0].passed
    assert results[0].related_span_ids == [span.span_id]


def test_json_path_equals_plain_text_final_output_fails_without_crashing() -> None:
    scenario = ScenarioSpec(
        id="scorers.json.fail",
        name="Scorers JSON fail",
        agent=AgentSpec(type="http", endpoint="http://127.0.0.1"),
        user=UserSpec(messages=["hi"]),
        tools=[],
        assertions=[AssertionSpec(type="json_path_equals", path="$.status", expected="ok")],
    )
    trace = RunTrace(scenario_id=scenario.id)

    results = evaluate_assertions(
        scenario,
        trace,
        "plain text",
        {"latency_ms": 0, "cost_usd": 0},
    )

    assert not results[0].passed
    assert "path error" in str(results[0].actual)
