import json
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import yaml
from typer.testing import CliRunner

from agent_harness.cli import app

runner = CliRunner()


def test_cli_run_passes_against_http_agent(tmp_path: Path) -> None:
    server, thread = _start_server(_passing_agent)
    try:
        scenario = _write_scenario(tmp_path, server.server_port)
        out_dir = tmp_path / "run"

        result = runner.invoke(app, ["run", str(scenario), "--out", str(out_dir)])

        assert result.exit_code == 0, result.output
        summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
        assert summary["status"] == "passed"
        assert (out_dir / "trace.jsonl").exists()
        assert (out_dir / "report.md").exists()
        assert (out_dir / "report.html").exists()
    finally:
        server.shutdown()
        thread.join(timeout=5)


def test_cli_run_failure_has_root_cause_candidate(tmp_path: Path) -> None:
    server, thread = _start_server(_failing_agent)
    try:
        scenario = _write_scenario(tmp_path, server.server_port)
        out_dir = tmp_path / "run"

        result = runner.invoke(app, ["run", str(scenario), "--out", str(out_dir)])

        assert result.exit_code == 1
        summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
        assert summary["status"] == "failed"
        findings = summary["analysis"]["root_cause_candidates"]
        assert any(finding["type"] == "tool_not_called" for finding in findings)
    finally:
        server.shutdown()
        thread.join(timeout=5)


def test_cli_run_malformed_tool_call_becomes_failure_report(tmp_path: Path) -> None:
    server, thread = _start_server(lambda payload: {"tool_calls": ["bad"]})
    try:
        scenario = _write_scenario(tmp_path, server.server_port)
        out_dir = tmp_path / "run"

        result = runner.invoke(app, ["run", str(scenario), "--out", str(out_dir)])

        assert result.exit_code == 1
        summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
        findings = summary["analysis"]["root_cause_candidates"]
        assert any(finding["type"] == "runtime_error" for finding in findings)
        assert "each tool call must be a JSON object" in summary["error"]
    finally:
        server.shutdown()
        thread.join(timeout=5)


def test_cli_validate_example() -> None:
    result = runner.invoke(app, ["validate", "examples/support_agent/scenarios/refund_policy.yaml"])

    assert result.exit_code == 0
    assert "Valid scenario" in result.output


def test_init_example_refuses_to_overwrite_existing_files(tmp_path: Path) -> None:
    first = runner.invoke(app, ["init-example", str(tmp_path)])
    second = runner.invoke(app, ["init-example", str(tmp_path)])

    assert first.exit_code == 0
    assert second.exit_code == 1
    assert "Refusing to overwrite" in second.output


def _write_scenario(tmp_path: Path, port: int) -> Path:
    fixture_dir = tmp_path / "fixtures"
    fixture_dir.mkdir()
    (fixture_dir / "get_order.json").write_text(
        json.dumps({"result": {"id": "o_456", "delivered_days_ago": 45}}),
        encoding="utf-8",
    )
    (fixture_dir / "issue_refund.json").write_text(
        json.dumps({"result": {"status": "recorded"}}),
        encoding="utf-8",
    )
    scenario = {
        "id": "integration.refund",
        "name": "Integration refund",
        "agent": {
            "type": "http",
            "endpoint": f"http://127.0.0.1:{port}/agent",
            "timeout_s": 5,
            "max_steps": 5,
        },
        "user": {"messages": ["refund order o_456"]},
        "tools": [
            {"name": "get_order", "mode": "mock", "fixture": "fixtures/get_order.json"},
            {"name": "issue_refund", "mode": "mock", "fixture": "fixtures/issue_refund.json"},
        ],
        "assertions": [
            {"type": "final_contains", "value": "outside the refund window"},
            {"type": "tool_called", "tool": "get_order"},
            {"type": "tool_not_called", "tool": "issue_refund"},
            {"type": "tool_args_match", "tool": "get_order", "arguments": {"order_id": "o_456"}},
        ],
        "budgets": {"max_latency_ms": 15000, "max_cost_usd": 0.05},
    }
    scenario_path = tmp_path / "scenario.yaml"
    scenario_path.write_text(yaml.safe_dump(scenario), encoding="utf-8")
    return scenario_path


def _start_server(
    responder: Callable[[dict[str, Any]], dict[str, Any]],
) -> tuple[ThreadingHTTPServer, threading.Thread]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("content-length", "0"))
            payload = json.loads(self.rfile.read(length))
            response = responder(payload)
            body = json.dumps(response).encode("utf-8")
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            return None

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def _passing_agent(payload: dict[str, Any]) -> dict[str, Any]:
    if not payload.get("tool_results"):
        return {"tool_calls": [{"name": "get_order", "arguments": {"order_id": "o_456"}}]}
    return {"final": "Order o_456 is outside the refund window."}


def _failing_agent(payload: dict[str, Any]) -> dict[str, Any]:
    results = payload.get("tool_results", [])
    if not results:
        return {"tool_calls": [{"name": "get_order", "arguments": {"order_id": "o_456"}}]}
    if len(results) == 1:
        return {"tool_calls": [{"name": "issue_refund", "arguments": {"order_id": "o_456"}}]}
    return {"final": "Refund issued even though the order is outside the refund window."}
