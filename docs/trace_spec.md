# TraceSpec v0

TraceSpec v0 uses a stable envelope and preserves framework-specific data in `raw`.

This is deliberate. LangGraph state transitions, single-loop ReAct traces, tool routers, and future OpenTelemetry/OpenInference imports do not share one clean internal shape. v0 therefore avoids destructive normalization.

## RunTrace

```json
{
  "run_id": "run_...",
  "scenario_id": "support.refund_policy.basic",
  "started_at": "2026-05-12T00:00:00Z",
  "ended_at": "2026-05-12T00:00:02Z",
  "status": "passed",
  "spans": [],
  "summary": {}
}
```

## TraceSpan

```json
{
  "span_id": "span_...",
  "parent_id": null,
  "type": "tool_call",
  "name": "get_order",
  "input": {"arguments": {"order_id": "o_456"}},
  "output": {"result": {"delivered_days_ago": 45}},
  "error": null,
  "metrics": {"latency_ms": 0, "cost_usd": 0},
  "attributes": {"mode": "mock"},
  "raw": {"fixture": {}}
}
```

## Span types

v0 emits:

- `agent_request`
- `tool_call`
- `assertion`
- `external_side_effect`
- `error`

Future importers may preserve richer framework-specific details in `raw` without changing the common envelope.

