from fastapi import FastAPI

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

