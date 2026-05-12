# ScenarioSpec v0

ScenarioSpec describes one repeatable agent test.

Required top-level fields:

- `id`: stable scenario identifier
- `name`: human-readable title
- `agent`: HTTP agent connection
- `user`: scripted user messages
- `tools`: declared sandbox tools; may be empty for tool-free scenarios
- `assertions`: deterministic pass/fail checks
- `budgets`: optional cost and latency budgets

## Agent

```yaml
agent:
  type: http
  endpoint: http://127.0.0.1:8000/agent
  timeout_s: 10
  max_steps: 4
```

Only `type: http` is supported in v0.1.

## Tools

```yaml
tools:
  - name: get_order
    mode: mock
    fixture: ../fixtures/get_order.json
    description: Look up an order by id.
```

Supported modes:

- `mock`: always returns the fixture's `result` or `returns`
- `replay`: returns the matching item in a fixture `calls` list

Undeclared tools fail the run.

Tool assertion types such as `tool_called`, `tool_not_called`, and `tool_args_match` must reference tools declared in the scenario.

## Assertions

Supported deterministic assertions:

- `final_contains`
- `final_regex`
- `tool_called`
- `tool_not_called`
- `tool_args_match`
- `json_path_equals`
- `max_latency_ms`
- `max_cost_usd`

Example:

```yaml
assertions:
  - type: tool_args_match
    tool: get_order
    arguments:
      order_id: o_456
```

`tool_args_match` checks that at least one call to the named tool contains the expected argument subset.
