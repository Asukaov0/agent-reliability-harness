"""TraceSpec v0.

TraceSpec deliberately uses a stable envelope with framework-specific data kept
in ``raw``. This is the escape hatch that lets LangGraph state transitions,
single-loop ReAct traces, and future OpenTelemetry/OpenInference imports coexist
without lossy normalization.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class SpanMetrics(BaseModel):
    model_config = ConfigDict(extra="allow")

    latency_ms: float | None = None
    cost_usd: float | None = None


class TraceSpan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    span_id: str = Field(default_factory=lambda: f"span_{uuid4().hex}")
    parent_id: str | None = None
    type: Literal[
        "agent_request",
        "model_call",
        "tool_call",
        "assertion",
        "external_side_effect",
        "error",
    ]
    name: str
    input: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    metrics: SpanMetrics = Field(default_factory=SpanMetrics)
    attributes: dict[str, Any] = Field(default_factory=dict)
    raw: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime = Field(default_factory=utc_now)
    ended_at: datetime | None = None


class RunTrace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(default_factory=lambda: f"run_{uuid4().hex}")
    scenario_id: str
    started_at: datetime = Field(default_factory=utc_now)
    ended_at: datetime | None = None
    status: Literal["running", "passed", "failed", "error"] = "running"
    spans: list[TraceSpan] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)

    def add_span(self, span: TraceSpan) -> TraceSpan:
        self.spans.append(span)
        return span

