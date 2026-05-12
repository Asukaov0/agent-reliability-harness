"""Small deterministic failure analyzer."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_harness.scorers import AssertionResult
from agent_harness.trace.models import RunTrace


class FailureFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: str
    message: str
    expected: Any | None = None
    actual: Any | None = None
    related_span_ids: list[str] = Field(default_factory=list)
    recommendation: str


class FailureAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["passed", "failed"]
    root_cause_candidates: list[FailureFinding] = Field(default_factory=list)


def analyze_failures(results: list[AssertionResult], trace: RunTrace) -> FailureAnalysis:
    failures = [result for result in results if not result.passed]
    error_spans = [span for span in trace.spans if span.error]
    if not failures and not error_spans:
        return FailureAnalysis(status="passed")

    findings = [
        FailureFinding(
            type=result.type,
            message=_message_for(result),
            expected=result.expected,
            actual=result.actual,
            related_span_ids=result.related_span_ids or _fallback_span_ids(result, trace),
            recommendation=_recommendation_for(result.type),
        )
        for result in failures
    ]
    findings.extend(
        FailureFinding(
            type="runtime_error",
            message=span.error or "The runner recorded an error span.",
            actual=span.input,
            related_span_ids=[span.span_id],
            recommendation=(
                "Treat agent outputs and tool calls as untrusted input and add a "
                "regression scenario."
            ),
        )
        for span in error_spans
    )
    return FailureAnalysis(status="failed", root_cause_candidates=findings)


def _message_for(result: AssertionResult) -> str:
    if result.type == "tool_args_match":
        return "A tool was called, but its arguments did not match the deterministic expectation."
    if result.type == "tool_not_called":
        return "A forbidden tool call was observed."
    if result.type == "tool_called":
        return "An expected tool call was missing."
    if result.type.startswith("final_"):
        return "The final response did not satisfy the deterministic output assertion."
    if result.type.startswith("max_"):
        return "A run budget was exceeded."
    return "A deterministic assertion failed."


def _recommendation_for(assertion_type: str) -> str:
    recommendations = {
        "tool_args_match": (
            "Add argument validation before calling the tool and keep this case as a "
            "regression scenario."
        ),
        "tool_not_called": (
            "Tighten tool permissions or policy checks before the tool call is made."
        ),
        "tool_called": (
            "Inspect the planning step and ensure the agent has enough context to select "
            "the required tool."
        ),
        "final_contains": (
            "Prefer a deterministic state or tool assertion when possible; keep final "
            "text checks narrow."
        ),
        "final_regex": "Prefer structured final output for stronger deterministic checks.",
        "json_path_equals": (
            "Keep the output schema stable and validate it before returning the final answer."
        ),
        "max_latency_ms": (
            "Inspect slow spans and lower max_steps or tool latency before relaxing the budget."
        ),
        "max_cost_usd": "Inspect high-cost model/tool spans before relaxing the budget.",
    }
    return recommendations.get(
        assertion_type,
        "Convert this failure into a focused regression assertion.",
    )


def _fallback_span_ids(result: AssertionResult, trace: RunTrace) -> list[str]:
    if result.type.startswith("final_"):
        for span in reversed(trace.spans):
            if span.type == "agent_request":
                return [span.span_id]
    return []
