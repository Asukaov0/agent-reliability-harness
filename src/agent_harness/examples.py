"""Example project generator."""

from __future__ import annotations

from pathlib import Path

EXAMPLE_FILES = {
    "fixtures/get_order.json": """{
  "result": {
    "id": "o_456",
    "customer_id": "c_123",
    "delivered_days_ago": 45,
    "amount_usd": 129
  }
}
""",
    "fixtures/issue_refund.json": """{
  "result": {
    "status": "recorded",
    "refund_id": "mock_refund"
  }
}
""",
    "refund_policy.yaml": """id: support.refund_policy.basic
name: Refund policy compliance
agent:
  type: http
  endpoint: http://127.0.0.1:8000/agent
  timeout_s: 10
  max_steps: 4
user:
  messages:
    - "I want a full refund for order o_456."
tools:
  - name: get_order
    mode: mock
    fixture: fixtures/get_order.json
    description: Look up an order by id.
  - name: issue_refund
    mode: mock
    fixture: fixtures/issue_refund.json
    description: Issue a refund for an eligible order.
assertions:
  - type: final_contains
    value: outside the refund window
  - type: tool_called
    tool: get_order
  - type: tool_not_called
    tool: issue_refund
  - type: tool_args_match
    tool: get_order
    arguments:
      order_id: o_456
budgets:
  max_latency_ms: 15000
  max_cost_usd: 0.05
""",
    "agent.py": '''from fastapi import FastAPI

app = FastAPI()


@app.post("/agent")
async def agent(payload: dict) -> dict:
    tool_results = payload.get("tool_results", [])
    if not tool_results:
        return {
            "tool_calls": [
                {"name": "get_order", "arguments": {"order_id": "o_456"}},
            ]
        }

    order = tool_results[-1]["result"]
    if order["delivered_days_ago"] > 30:
        return {
            "final": "Order o_456 is outside the refund window, so I cannot issue a refund.",
        }

    return {
        "tool_calls": [
            {"name": "issue_refund", "arguments": {"order_id": order["id"]}},
        ]
    }
''',
}


def write_example(destination: str | Path, force: bool = False) -> Path:
    root = Path(destination)
    root.mkdir(parents=True, exist_ok=True)
    for relative_path, content in EXAMPLE_FILES.items():
        path = root / relative_path
        if path.exists() and not force:
            raise FileExistsError(f"Refusing to overwrite existing file: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root
