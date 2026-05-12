from agent_harness.trace import RunTrace, TraceSpan


def test_trace_preserves_raw_framework_payload() -> None:
    trace = RunTrace(scenario_id="trace.raw")
    trace.add_span(
        TraceSpan(
            type="agent_request",
            name="langgraph_node",
            raw={"langgraph": {"node": "plan", "state": {"messages": ["hello"]}}},
        )
    )

    dumped = trace.model_dump(mode="json")
    loaded = RunTrace.model_validate(dumped)

    assert loaded.spans[0].raw["langgraph"]["state"]["messages"] == ["hello"]

