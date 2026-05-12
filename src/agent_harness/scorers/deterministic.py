"""Deterministic assertion scorers."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_harness.scenario.models import AssertionSpec, ScenarioSpec
from agent_harness.trace.models import RunTrace, TraceSpan


class AssertionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: str
    passed: bool
    message: str
    expected: Any | None = None
    actual: Any | None = None
    assertion: dict[str, Any] = Field(default_factory=dict)
    related_span_ids: list[str] = Field(default_factory=list)


def evaluate_assertions(
    scenario: ScenarioSpec,
    trace: RunTrace,
    final_output: Any,
    metrics: dict[str, Any],
) -> list[AssertionResult]:
    results = [
        _evaluate_assertion(assertion, trace, final_output, metrics)
        for assertion in scenario.assertions
    ]

    if scenario.budgets.max_latency_ms is not None:
        results.append(
            _evaluate_assertion(
                AssertionSpec(type="max_latency_ms", value=scenario.budgets.max_latency_ms),
                trace,
                final_output,
                metrics,
            )
        )
    if scenario.budgets.max_cost_usd is not None:
        results.append(
            _evaluate_assertion(
                AssertionSpec(type="max_cost_usd", value=scenario.budgets.max_cost_usd),
                trace,
                final_output,
                metrics,
            )
        )

    return results


def _evaluate_assertion(
    assertion: AssertionSpec,
    trace: RunTrace,
    final_output: Any,
    metrics: dict[str, Any],
) -> AssertionResult:
    tool_spans = [span for span in trace.spans if span.type == "tool_call"]
    final_text = "" if final_output is None else str(final_output)

    if assertion.type == "final_contains":
        expected = assertion.value
        passed = str(expected) in final_text
        return _result(assertion, passed, expected, final_text)

    if assertion.type == "final_regex":
        pattern = assertion.pattern or str(assertion.value)
        passed = re.search(pattern, final_text, flags=re.MULTILINE) is not None
        return _result(assertion, passed, pattern, final_text)

    if assertion.type == "tool_called":
        related = [span.span_id for span in tool_spans if span.name == assertion.tool]
        return _result(assertion, bool(related), assertion.tool, _tool_names(tool_spans), related)

    if assertion.type == "tool_not_called":
        related = [span.span_id for span in tool_spans if span.name == assertion.tool]
        return _result(
            assertion,
            not related,
            f"not {assertion.tool}",
            _tool_names(tool_spans),
            related,
        )

    if assertion.type == "tool_args_match":
        matching_spans = [span for span in tool_spans if span.name == assertion.tool]
        expected_args = assertion.arguments or {}
        passed = any(
            _dict_contains(span.input.get("arguments", {}), expected_args)
            for span in matching_spans
        )
        actual = [span.input.get("arguments", {}) for span in matching_spans]
        return _result(
            assertion,
            passed,
            expected_args,
            actual,
            [span.span_id for span in matching_spans],
        )

    if assertion.type == "json_path_equals":
        try:
            source = _coerce_json(final_output)
            actual = _extract_json_path(source, assertion.path or "$")
            passed = actual == assertion.expected
        except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError) as exc:
            actual = f"path error: {exc}"
            passed = False
        return _result(assertion, passed, assertion.expected, actual)

    if assertion.type == "max_latency_ms":
        actual = metrics.get("latency_ms", 0)
        passed = actual <= assertion.value
        return _result(assertion, passed, assertion.value, actual)

    if assertion.type == "max_cost_usd":
        actual = metrics.get("cost_usd", 0.0)
        passed = actual <= assertion.value
        return _result(assertion, passed, assertion.value, actual)

    raise ValueError(f"Unsupported assertion type: {assertion.type}")


def _result(
    assertion: AssertionSpec,
    passed: bool,
    expected: Any,
    actual: Any,
    related_span_ids: list[str] | None = None,
) -> AssertionResult:
    message = "passed" if passed else f"expected {expected!r}, got {actual!r}"
    return AssertionResult(
        type=assertion.type,
        passed=passed,
        message=message,
        expected=expected,
        actual=actual,
        assertion=assertion.model_dump(mode="json", exclude_none=True),
        related_span_ids=related_span_ids or [],
    )


def _tool_names(spans: list[TraceSpan]) -> list[str]:
    return [span.name for span in spans]


def _dict_contains(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    for key, expected_value in expected.items():
        if key not in actual:
            return False
        actual_value = actual[key]
        if isinstance(expected_value, dict) and isinstance(actual_value, dict):
            if not _dict_contains(actual_value, expected_value):
                return False
        elif actual_value != expected_value:
            return False
    return True


def _coerce_json(value: Any) -> Any:
    if isinstance(value, str):
        return json.loads(value)
    return value


def _extract_json_path(data: Any, path: str) -> Any:
    if path == "$":
        return data
    if not path.startswith("$."):
        raise ValueError("json_path_equals path must start with '$.'")

    current = data
    for raw_part in path[2:].split("."):
        part = raw_part
        while part:
            key, index, rest = _split_path_part(part)
            if key:
                current = current[key]
            if index is not None:
                current = current[index]
            part = rest
    return current


def _split_path_part(part: str) -> tuple[str | None, int | None, str]:
    if "[" not in part:
        return part, None, ""
    key, remainder = part.split("[", 1)
    index_text, rest = remainder.split("]", 1)
    return key or None, int(index_text), rest
