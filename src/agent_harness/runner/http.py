"""HTTP Agent runner."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

import httpx

from agent_harness.analyzers import FailureAnalysis, analyze_failures
from agent_harness.reporters import write_reports
from agent_harness.sandbox import SandboxError, ToolSandbox
from agent_harness.scenario import ScenarioSpec, load_scenario
from agent_harness.scorers import AssertionResult, evaluate_assertions
from agent_harness.trace import RunTrace, SpanMetrics, TraceSpan, write_run_outputs
from agent_harness.trace.models import utc_now


class RunnerError(RuntimeError):
    """Raised when the scenario runner cannot complete."""


@dataclass
class RunOutcome:
    run_dir: Path
    trace: RunTrace
    final_output: Any
    assertion_results: list[AssertionResult]
    analysis: FailureAnalysis
    summary: dict[str, Any]

    @property
    def passed(self) -> bool:
        return self.summary["status"] == "passed"


def run_scenario_file(scenario_path: str | Path, out_dir: str | Path | None = None) -> RunOutcome:
    scenario_file = Path(scenario_path).resolve()
    scenario = load_scenario(scenario_file)
    output_dir = _resolve_output_dir(out_dir)
    return _run_http_scenario(scenario, scenario_file, output_dir)


def _run_http_scenario(
    scenario: ScenarioSpec,
    scenario_path: Path,
    output_dir: Path,
) -> RunOutcome:
    trace = RunTrace(scenario_id=scenario.id)
    sandbox = ToolSandbox(scenario, scenario_path)
    messages = [{"role": "user", "content": message} for message in scenario.user.messages]
    tool_results: list[dict[str, Any]] = []
    final_output: Any = None
    total_latency_ms = 0.0
    total_cost_usd = 0.0
    error: str | None = None
    steps = 0

    with httpx.Client(timeout=scenario.agent.timeout_s, trust_env=False) as client:
        for step in range(scenario.agent.max_steps):
            steps = step + 1
            payload = {
                "scenario_id": scenario.id,
                "messages": messages,
                "tools": sandbox.available_tools(),
                "tool_results": tool_results,
                "step": step,
            }
            started = utc_now()
            tick = perf_counter()
            try:
                response = client.post(scenario.agent.endpoint, json=payload)
                latency_ms = (perf_counter() - tick) * 1000
                total_latency_ms += latency_ms
                response.raise_for_status()
                response_data = response.json()
                cost_usd = _extract_cost(response_data)
                total_cost_usd += cost_usd
                agent_span = TraceSpan(
                    type="agent_request",
                    name="http_agent",
                    input=payload,
                    output=(
                        response_data
                        if isinstance(response_data, dict)
                        else {"response": response_data}
                    ),
                    metrics=SpanMetrics(latency_ms=latency_ms, cost_usd=cost_usd),
                    attributes={"endpoint": scenario.agent.endpoint, "step": step},
                    raw={"http_status": response.status_code, "response": response_data},
                    started_at=started,
                    ended_at=utc_now(),
                )
                trace.add_span(agent_span)
            except (httpx.HTTPError, ValueError) as exc:
                error = str(exc)
                trace.add_span(
                    TraceSpan(
                        type="error",
                        name="http_agent",
                        input=payload,
                        error=error,
                        started_at=started,
                        ended_at=utc_now(),
                    )
                )
                break

            if not isinstance(response_data, dict):
                error = "HTTP agent response must be a JSON object"
                _add_error_span(trace, "http_agent", payload, error, parent_id=agent_span.span_id)
                break

            if "final" in response_data or "final_output" in response_data:
                final_output = response_data.get("final", response_data.get("final_output"))
                break

            tool_calls = response_data.get("tool_calls", [])
            if not tool_calls:
                final_output = response_data.get("message", "")
                break

            if not isinstance(tool_calls, list):
                error = "agent response tool_calls must be a list"
                _add_error_span(
                    trace,
                    "tool_calls",
                    response_data,
                    error,
                    parent_id=agent_span.span_id,
                )
                break

            for call in tool_calls:
                if not isinstance(call, dict):
                    error = "each tool call must be a JSON object"
                    _add_error_span(trace, "tool_call", {"call": call}, error, agent_span.span_id)
                    break

                name = call.get("name")
                if not isinstance(name, str) or not name.strip():
                    error = "tool call name must be a non-empty string"
                    _add_error_span(trace, "tool_call", {"call": call}, error, agent_span.span_id)
                    break

                arguments = call.get("arguments", {})
                if arguments is None:
                    arguments = {}
                if not isinstance(arguments, dict):
                    error = "tool call arguments must be a JSON object"
                    _add_error_span(trace, "tool_call", {"call": call}, error, agent_span.span_id)
                    break

                try:
                    execution = sandbox.execute(name, arguments, parent_id=agent_span.span_id)
                    trace.add_span(execution.span)
                    tool_results.append(
                        {
                            "name": execution.name,
                            "arguments": execution.arguments,
                            "result": execution.result,
                        }
                    )
                except (KeyError, AttributeError, SandboxError) as exc:
                    error = str(exc)
                    span = getattr(exc, "span", None)
                    if span is not None:
                        trace.add_span(span)
                    else:
                        trace.add_span(
                            TraceSpan(
                                parent_id=agent_span.span_id,
                                type="error",
                                name="tool_call",
                                input={"call": call},
                                error=error,
                                ended_at=utc_now(),
                            )
                        )
                    break
            if error:
                break
        else:
            error = f"agent did not return final output within max_steps={scenario.agent.max_steps}"
            _add_error_span(trace, "max_steps", {"max_steps": scenario.agent.max_steps}, error)

    metrics = {
        "latency_ms": total_latency_ms,
        "cost_usd": total_cost_usd,
        "steps": steps,
        "tool_calls": len([span for span in trace.spans if span.type == "tool_call"]),
    }
    assertion_results = evaluate_assertions(scenario, trace, final_output, metrics)
    analysis = analyze_failures(assertion_results, trace)
    for result in assertion_results:
        trace.add_span(
            TraceSpan(
                type="assertion",
                name=result.type,
                input={"assertion": result.assertion},
                output=result.model_dump(mode="json"),
                attributes={"passed": result.passed},
                ended_at=utc_now(),
            )
        )
    status = (
        "passed"
        if error is None and all(result.passed for result in assertion_results)
        else "failed"
    )
    trace.status = status
    trace.ended_at = utc_now()

    summary = {
        "run_id": trace.run_id,
        "scenario_id": scenario.id,
        "scenario_name": scenario.name,
        "status": status,
        "error": error,
        "final_output": final_output,
        "metrics": metrics,
        "assertions": [result.model_dump(mode="json") for result in assertion_results],
        "analysis": analysis.model_dump(mode="json"),
    }
    trace.summary = summary
    write_run_outputs(trace, output_dir, summary)
    write_reports(output_dir, summary)

    return RunOutcome(
        run_dir=output_dir,
        trace=trace,
        final_output=final_output,
        assertion_results=assertion_results,
        analysis=analysis,
        summary=summary,
    )


def _resolve_output_dir(out_dir: str | Path | None) -> Path:
    if out_dir is not None:
        return Path(out_dir).resolve()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return Path("runs") / stamp


def _add_error_span(
    trace: RunTrace,
    name: str,
    input_data: dict[str, Any],
    error: str,
    parent_id: str | None = None,
) -> None:
    trace.add_span(
        TraceSpan(
            parent_id=parent_id,
            type="error",
            name=name,
            input=input_data,
            error=error,
            ended_at=utc_now(),
        )
    )


def _extract_cost(response_data: Any) -> float:
    if not isinstance(response_data, dict):
        return 0.0
    metrics = response_data.get("metrics")
    if isinstance(metrics, dict):
        value = metrics.get("cost_usd", 0.0)
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0
    return 0.0
