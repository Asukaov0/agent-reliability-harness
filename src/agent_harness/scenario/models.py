"""ScenarioSpec v0 models.

The v0 schema is intentionally narrow. A scenario must declare the HTTP agent,
user messages, tools, deterministic assertions, and optional budgets. This keeps
early tests reproducible and avoids promising deep sandbox behavior too soon.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ASSERTION_TYPES = {
    "final_contains",
    "final_regex",
    "tool_called",
    "tool_not_called",
    "tool_args_match",
    "json_path_equals",
    "max_latency_ms",
    "max_cost_usd",
}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AgentSpec(StrictModel):
    type: Literal["http"]
    endpoint: str
    timeout_s: float = Field(default=30.0, gt=0)
    max_steps: int = Field(default=8, ge=1, le=50)

    @field_validator("endpoint")
    @classmethod
    def endpoint_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("agent.endpoint must not be empty")
        return value


class UserSpec(StrictModel):
    messages: list[str] = Field(min_length=1)

    @field_validator("messages")
    @classmethod
    def messages_must_not_be_empty(cls, value: list[str]) -> list[str]:
        if any(not message.strip() for message in value):
            raise ValueError("user.messages cannot contain empty messages")
        return value


class ToolSpec(StrictModel):
    name: str
    mode: Literal["mock", "replay"]
    fixture: str
    description: str | None = None

    @field_validator("name", "fixture")
    @classmethod
    def text_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("tool name and fixture must not be empty")
        return value


class BudgetSpec(StrictModel):
    max_latency_ms: int | None = Field(default=None, ge=0)
    max_cost_usd: float | None = Field(default=None, ge=0)


class AssertionSpec(StrictModel):
    type: Literal[
        "final_contains",
        "final_regex",
        "tool_called",
        "tool_not_called",
        "tool_args_match",
        "json_path_equals",
        "max_latency_ms",
        "max_cost_usd",
    ]
    value: Any | None = None
    pattern: str | None = None
    tool: str | None = None
    arguments: dict[str, Any] | None = None
    path: str | None = None
    expected: Any | None = None

    @model_validator(mode="after")
    def validate_fields_for_type(self) -> AssertionSpec:
        if self.type == "final_contains" and "value" not in self.model_fields_set:
            raise ValueError("final_contains requires value")
        if self.type == "final_regex" and not (self.pattern or self.value):
            raise ValueError("final_regex requires pattern or value")
        if self.type in {"tool_called", "tool_not_called"} and not self.tool:
            raise ValueError(f"{self.type} requires tool")
        if self.type == "tool_args_match":
            if not self.tool:
                raise ValueError("tool_args_match requires tool")
            if self.arguments is None:
                raise ValueError("tool_args_match requires arguments")
        if self.type == "json_path_equals":
            if not self.path:
                raise ValueError("json_path_equals requires path")
            if "expected" not in self.model_fields_set:
                raise ValueError("json_path_equals requires expected")
        if self.type in {"max_latency_ms", "max_cost_usd"}:
            if "value" not in self.model_fields_set:
                raise ValueError(f"{self.type} requires value")
            if not _is_non_negative_number(self.value):
                raise ValueError(f"{self.type} value must be a non-negative number")
        return self


class ScenarioSpec(StrictModel):
    id: str
    name: str
    agent: AgentSpec
    user: UserSpec
    tools: list[ToolSpec] = Field(default_factory=list)
    assertions: list[AssertionSpec] = Field(min_length=1)
    budgets: BudgetSpec = Field(default_factory=BudgetSpec)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("id", "name")
    @classmethod
    def identifiers_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("scenario id and name must not be empty")
        return value

    @model_validator(mode="after")
    def tool_names_must_be_unique(self) -> ScenarioSpec:
        names = [tool.name for tool in self.tools]
        if len(names) != len(set(names)):
            raise ValueError("tool names must be unique")
        unknown_tools = [
            assertion.tool
            for assertion in self.assertions
            if assertion.tool is not None and assertion.tool not in names
        ]
        if unknown_tools:
            raise ValueError(f"assertions reference undeclared tools: {sorted(set(unknown_tools))}")
        return self


def _is_non_negative_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if not isinstance(value, int | float):
        return False
    return value >= 0
