from __future__ import annotations
import json
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from .models import AdvisorReport, Severity

console = Console()
_SEVERITY_STYLE = {Severity.CRITICAL: "bold red", Severity.WARNING: "yellow", Severity.INFO: "dim"}
_SCORE_STYLE    = {"HEALTHY": "bold green", "FAIR": "bold yellow", "NEEDS ATTENTION": "bold red"}

def print_report(report: AdvisorReport) -> None:
    score = report.health_score; label = report.score_label; counts = report.counts()
    h = Text()
    h.append(f"mongo-advisor  ·  {report.host}:{report.port}  ·  MongoDB {report.mongo_version}\n", style="bold")
    h.append(f"Health score: {score} / 100  ", style=_SCORE_STYLE[label])
    h.append(label, style=_SCORE_STYLE[label])
    console.print(Panel(h, expand=False, border_style="blue")); console.print()

    findings = report.findings
    if not findings:
        console.print("[bold green]No issues found — MongoDB looks healthy.[/]"); return

    for f in findings:
        style = _SEVERITY_STYLE[f.severity]
        console.print(Text.assemble(
            (f"  {f.severity.value:<10}", style), (" ", ""),
            (f"[{f.check}]  ", "bold dim"), (f.title, "bold")))
        console.print(f"               {f.detail}", style="dim")
        console.print(f"               → {f.recommendation}", style="cyan")
        console.print()

    parts = [f"{counts['CRITICAL']} critical", f"{counts['WARNING']} warning", f"{counts['INFO']} info"]
    console.print(f"  [dim]{len(findings)} finding{'s' if len(findings)!=1 else ''}  ·  {'  ·  '.join(parts)}[/]")

def print_json(report: AdvisorReport) -> None:
    out = {"host": report.host, "port": report.port, "mongo_version": report.mongo_version,
           "health_score": report.health_score, "score_label": report.score_label,
           "counts": report.counts(),
           "findings": [{"check": f.check, "severity": f.severity.value, "title": f.title,
                         "detail": f.detail, "recommendation": f.recommendation, "data": f.data}
                        for f in report.findings]}
    console.print_json(json.dumps(out, indent=2, default=str))
