# Tool Sandbox Boundary

The v0.1 Tool Sandbox is intentionally shallow and explicit.

It supports:

- tools declared in ScenarioSpec
- mock fixtures
- replay fixtures
- fixture paths confined to the scenario project root
- deterministic recording into TraceSpec spans

It does not support automatic replay for:

- local filesystem state
- Pandas or dataframe mutations
- SQL databases
- vector databases
- browsers
- arbitrary network services

Those systems can be modeled later through explicit adapters. Until then, run untrusted agents inside OS-level isolation and expose only safe declared tools.

## Fixture root

Fixture paths are resolved relative to the scenario file directory. If the scenario file is inside a directory named `scenarios`, the sandbox root is that directory's parent, so sibling directories such as `fixtures` are allowed:

```text
support_agent/
  scenarios/refund_policy.yaml
  fixtures/get_order.json
```

Paths that escape the inferred root are rejected before the fixture is read.

## Mock fixture

```json
{
  "result": {
    "id": "o_456",
    "delivered_days_ago": 45
  }
}
```

## Replay fixture

```json
{
  "calls": [
    {
      "arguments": {"order_id": "o_456"},
      "result": {"id": "o_456"}
    }
  ]
}
```

Replay mode requires exact argument equality.
