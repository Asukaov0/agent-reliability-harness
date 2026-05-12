"""Markdown and HTML reports."""

# ruff: noqa: E501

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jinja2 import Template


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        f"# Agent Harness Report: {summary['status'].upper()}",
        "",
        f"- Scenario: `{summary['scenario_id']}`",
        f"- Run: `{summary['run_id']}`",
        f"- Latency: `{summary['metrics'].get('latency_ms', 0):.2f} ms`",
        f"- Cost: `${summary['metrics'].get('cost_usd', 0):.6f}`",
        f"- Tool calls: `{summary['metrics'].get('tool_calls', 0)}`",
        "",
        "## Assertions",
        "",
    ]
    for result in summary["assertions"]:
        mark = "PASS" if result["passed"] else "FAIL"
        lines.append(f"- **{mark}** `{result['type']}`: {result['message']}")

    findings = summary.get("analysis", {}).get("root_cause_candidates", [])
    if findings:
        lines.extend(["", "## Root Cause Candidates", ""])
        for finding in findings:
            spans = ", ".join(finding.get("related_span_ids", [])) or "n/a"
            lines.append(f"- `{finding['type']}` on spans `{spans}`: {finding['message']}")
            lines.append(f"  Recommendation: {finding['recommendation']}")

    lines.extend(
        [
            "",
            "## Final Output",
            "",
            "```text",
            str(summary.get("final_output", "")),
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def render_html(summary: dict[str, Any]) -> str:
    template = Template(
        """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Agent Harness Report</title>
  <style>
    :root { color-scheme: light dark; font-family: Inter, ui-sans-serif, system-ui, sans-serif; }
    body { margin: 0; background: #f7f7f4; color: #202124; }
    main { max-width: 980px; margin: 0 auto; padding: 32px 20px 56px; }
    h1, h2 { letter-spacing: 0; }
    .status { display: inline-block; padding: 4px 10px; border-radius: 6px; font-weight: 700; }
    .passed { background: #d7f5df; color: #126b2f; }
    .failed, .error { background: #ffe1d9; color: #9b2c1c; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
    .metric, .section { border: 1px solid #d8d8d0; background: #fff; border-radius: 8px; padding: 14px; }
    .assertion { border-left: 4px solid #999; padding: 10px 12px; margin: 8px 0; background: #fff; }
    .assertion.pass { border-color: #1f8a46; }
    .assertion.fail { border-color: #c4492d; }
    code, pre { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; }
    @media (prefers-color-scheme: dark) {
      body { background: #171717; color: #f2f2ed; }
      .metric, .section, .assertion { background: #202020; border-color: #383830; }
    }
  </style>
</head>
<body>
<main>
  <h1>Agent Harness Report <span class="status {{ summary.status }}">{{ summary.status|upper }}</span></h1>
  <p><strong>Scenario:</strong> <code>{{ summary.scenario_id }}</code></p>
  <p><strong>Run:</strong> <code>{{ summary.run_id }}</code></p>

  <div class="grid">
    <div class="metric"><strong>Latency</strong><br>{{ "%.2f"|format(summary.metrics.latency_ms) }} ms</div>
    <div class="metric"><strong>Cost</strong><br>${{ "%.6f"|format(summary.metrics.cost_usd) }}</div>
    <div class="metric"><strong>Tool calls</strong><br>{{ summary.metrics.tool_calls }}</div>
    <div class="metric"><strong>Steps</strong><br>{{ summary.metrics.steps }}</div>
  </div>

  <h2>Assertions</h2>
  {% for result in summary.assertions %}
  <div class="assertion {{ 'pass' if result.passed else 'fail' }}">
    <strong>{{ 'PASS' if result.passed else 'FAIL' }}</strong>
    <code>{{ result.type }}</code>
    <div>{{ result.message }}</div>
  </div>
  {% endfor %}

  {% if summary.analysis.root_cause_candidates %}
  <h2>Root Cause Candidates</h2>
  {% for finding in summary.analysis.root_cause_candidates %}
  <div class="section">
    <strong><code>{{ finding.type }}</code></strong>
    <p>{{ finding.message }}</p>
    <p><strong>Related spans:</strong> <code>{{ finding.related_span_ids|join(', ') or 'n/a' }}</code></p>
    <p><strong>Recommendation:</strong> {{ finding.recommendation }}</p>
  </div>
  {% endfor %}
  {% endif %}

  <h2>Final Output</h2>
  <pre class="section">{{ summary.final_output }}</pre>
</main>
</body>
</html>
"""
    )
    return template.render(summary=summary)


def write_reports(run_dir: str | Path, summary: dict[str, Any]) -> None:
    output_dir = Path(run_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "report.md").write_text(render_markdown(summary), encoding="utf-8")
    (output_dir / "report.html").write_text(render_html(summary), encoding="utf-8")
    (output_dir / "summary.pretty.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
