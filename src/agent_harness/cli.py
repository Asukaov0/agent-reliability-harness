"""Command line interface."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from agent_harness import __version__
from agent_harness.examples import write_example
from agent_harness.reporters import render_html, render_markdown
from agent_harness.runner import RunnerError, run_scenario_file
from agent_harness.sandbox import SandboxError
from agent_harness.scenario import ScenarioLoadError, load_scenario

app = typer.Typer(
    name="agent-harness",
    help="Trace-first reliability testing for AI agents.",
    no_args_is_help=True,
)
console = Console()


def version_callback(value: bool) -> None:
    if value:
        console.print(f"agent-reliability-harness {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool | None,
        typer.Option("--version", callback=version_callback, help="Show the version and exit."),
    ] = None,
) -> None:
    return None


@app.command()
def validate(
    scenario: Annotated[Path, typer.Argument(help="Path to a scenario YAML file.")],
) -> None:
    """Validate a ScenarioSpec file."""

    try:
        loaded = load_scenario(scenario)
    except ScenarioLoadError as exc:
        console.print(f"[red]Invalid scenario:[/red] {exc}")
        raise typer.Exit(1) from exc

    console.print(f"[green]Valid scenario:[/green] {loaded.id}")


@app.command()
def run(
    scenario: Annotated[Path, typer.Argument(help="Path to a scenario YAML file.")],
    out: Annotated[
        Path | None,
        typer.Option("--out", help="Run output directory. Defaults to runs/<timestamp>."),
    ] = None,
) -> None:
    """Run a scenario against an HTTP Agent."""

    try:
        outcome = run_scenario_file(scenario, out)
    except (ScenarioLoadError, SandboxError, RunnerError, OSError, ValueError) as exc:
        console.print(f"[red]Run failed:[/red] {exc}")
        raise typer.Exit(2) from exc

    status_style = "green" if outcome.passed else "red"
    console.print(f"[{status_style}]{outcome.summary['status'].upper()}[/{status_style}]")
    console.print(f"Run directory: {outcome.run_dir}")
    console.print(f"Report: {outcome.run_dir / 'report.html'}")
    raise typer.Exit(0 if outcome.passed else 1)


@app.command()
def report(
    run_dir: Annotated[Path, typer.Argument(help="Run directory containing summary.json.")],
    format: Annotated[
        str,
        typer.Option("--format", help="Report format: html, markdown, or json."),
    ] = "markdown",
    write: Annotated[
        bool,
        typer.Option("--write", help="Write the rendered report back into the run directory."),
    ] = False,
) -> None:
    """Render or print a report from an existing run directory."""

    summary_path = run_dir / "summary.json"
    if not summary_path.exists():
        console.print(f"[red]Missing summary:[/red] {summary_path}")
        raise typer.Exit(1)

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if format == "json":
        console.print_json(data=summary)
        return
    if format == "markdown":
        text = render_markdown(summary)
        if write:
            (run_dir / "report.md").write_text(text, encoding="utf-8")
        console.print(text)
        return
    if format == "html":
        text = render_html(summary)
        if write:
            path = run_dir / "report.html"
            path.write_text(text, encoding="utf-8")
            console.print(f"HTML report: {path}")
        else:
            console.print(text)
        return

    console.print("[red]Unsupported format. Use html, markdown, or json.[/red]")
    raise typer.Exit(1)


@app.command("init-example")
def init_example(
    destination: Annotated[
        Path,
        typer.Argument(help="Directory to write the example project into."),
    ],
    force: Annotated[
        bool,
        typer.Option("--force", help="Overwrite files that already exist."),
    ] = False,
) -> None:
    """Write a small support-agent example project."""

    try:
        root = write_example(destination, force=force)
    except FileExistsError as exc:
        console.print(f"[red]Example already exists:[/red] {exc}")
        console.print("Re-run with --force to overwrite generated example files.")
        raise typer.Exit(1) from exc
    console.print(f"[green]Example written:[/green] {root}")
