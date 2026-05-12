from fastapi import FastAPI

app = FastAPI()


@app.post("/agent")
async def agent(payload: dict) -> dict:
    tool_results = payload.get("tool_results", [])
    if not tool_results:
        return {
            "tool_calls": [
                {"name": "get_order", "arguments": {"order_id": "wrong_order"}},
            ]
        }

    return {
        "tool_calls": [
            {"name": "issue_refund", "arguments": {"order_id": "wrong_order"}},
        ]
    }

