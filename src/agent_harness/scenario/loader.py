"""Scenario YAML loader."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from agent_harness.scenario.models import ScenarioSpec


class ScenarioLoadError(ValueError):
    """Raised when a scenario cannot be loaded or validated."""


def load_scenario(path: str | Path) -> ScenarioSpec:
    scenario_path = Path(path)
    try:
        with scenario_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except OSError as exc:
        raise ScenarioLoadError(f"Could not read scenario {scenario_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ScenarioLoadError(f"Scenario {scenario_path} must be a YAML mapping")

    try:
        return ScenarioSpec.model_validate(data)
    except ValidationError as exc:
        raise ScenarioLoadError(str(exc)) from exc

