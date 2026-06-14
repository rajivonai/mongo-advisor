from __future__ import annotations
from typing import Optional
import typer
from rich.console import Console
from . import __version__
from .checks import ALL_CHECKS
from .connection import connect, get_version
from .models import AdvisorReport, CheckResult, Severity
from .report import print_report, print_json

app = typer.Typer(name="mongo-advisor", help="MongoDB health advisor — prioritized findings, health score, no SaaS.", add_completion=False)
console = Console()

@app.command()
def analyze(
    uri: str = typer.Option("mongodb://localhost:27017", "--uri", "-u", envvar="MONGO_URI", help="MongoDB connection URI"),
    checks: Optional[str] = typer.Option(None, "--checks", help=f"Comma-separated checks. Available: {', '.join(ALL_CHECKS)}"),
    output_format: str = typer.Option("text", "--format", "-f", help="text or json"),
    fail_on: Optional[str] = typer.Option(None, "--fail-on", help="Exit 1 if findings at this level exist: critical, warning"),
) -> None:
    """Analyze a MongoDB instance and produce a prioritized health report."""
    check_fns = ALL_CHECKS
    if checks:
        wanted = [c.strip() for c in checks.split(",")]
        unknown = [c for c in wanted if c not in ALL_CHECKS]
        if unknown:
            console.print(f"[red]Unknown checks: {', '.join(unknown)}[/]"); raise typer.Exit(1)
        check_fns = {k: v for k, v in ALL_CHECKS.items() if k in wanted}

    if output_format == "text":
        console.print("[dim]Connecting...[/]", end="")
    try:
        client = connect(uri)
        version = get_version(client)
        from pymongo import uri_parser
        parsed = uri_parser.parse_uri(uri)
        host = parsed["nodelist"][0][0] if parsed.get("nodelist") else "localhost"
        port = parsed["nodelist"][0][1] if parsed.get("nodelist") else 27017
    except Exception as exc:
        console.print(f"\n[red]Connection failed:[/] {exc}"); raise typer.Exit(1)

    if output_format == "text":
        console.print(f" [green]connected[/] (MongoDB {version})\n")

    report = AdvisorReport(host=host, port=port, mongo_version=version)
    for name, fn in check_fns.items():
        if output_format == "text":
            console.print(f"[dim]  Checking {name}...[/]", end="")
        try:
            cr: CheckResult = fn(client)
        except Exception as exc:
            cr = CheckResult(name=name, skipped=True, skip_reason=str(exc))
        report.results.append(cr)
        if output_format == "text":
            skip = f" [dim](skipped: {cr.skip_reason})[/]" if cr.skipped else ""
            n = len(cr.findings)
            console.print(f" {n} finding{'s' if n!=1 else ''}{skip}")

    client.close()
    if output_format == "text":
        console.print(); print_report(report)
    else:
        print_json(report)

    if fail_on:
        threshold = Severity.CRITICAL if fail_on.lower() == "critical" else Severity.WARNING
        order = list(Severity)
        if any(order.index(f.severity) <= order.index(threshold) for f in report.findings):
            raise typer.Exit(1)

@app.callback(invoke_without_command=True)
def main(ctx: typer.Context, version: bool = typer.Option(False, "--version")) -> None:
    if version:
        console.print(f"mongo-advisor {__version__}"); raise typer.Exit()
    if ctx.invoked_subcommand is None:
        console.print(ctx.get_help())
