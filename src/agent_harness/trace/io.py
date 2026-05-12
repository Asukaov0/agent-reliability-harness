"""Trace output helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agent_harness.trace.models import RunTrace


def to_jsonable(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return value


def write_run_outputs(trace: RunTrace, run_dir: str | Path, summary: dict[str, Any]) -> None:
    output_dir = Path(run_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    trace_path = output_dir / "trace.jsonl"
    with trace_path.open("w", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {"record_type": "run", "run": trace.model_dump(mode="json", exclude={"spans"})},
                ensure_ascii=False,
            )
            + "\n"
        )
        for span in trace.spans:
            handle.write(
                json.dumps(
                    {"record_type": "span", "span": span.model_dump(mode="json")},
                    ensure_ascii=False,
                )
                + "\n"
            )

    summary_path = output_dir / "summary.json"
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
