from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING  = "WARNING"
    INFO     = "INFO"

_DEDUCTIONS = {Severity.CRITICAL: 15, Severity.WARNING: 5, Severity.INFO: 0}

@dataclass
class Finding:
    check: str
    severity: Severity
    title: str
    detail: str
    recommendation: str
    data: dict[str, Any] = field(default_factory=dict)

@dataclass
class CheckResult:
    name: str
    findings: list[Finding] = field(default_factory=list)
    skipped: bool = False
    skip_reason: str = ""

    def add(self, severity: Severity, title: str, detail: str, recommendation: str, **data: Any) -> None:
        self.findings.append(Finding(check=self.name, severity=severity, title=title,
                                     detail=detail, recommendation=recommendation, data=data))

@dataclass
class AdvisorReport:
    host: str
    port: int
    mongo_version: str
    results: list[CheckResult] = field(default_factory=list)

    @property
    def findings(self) -> list[Finding]:
        all_f: list[Finding] = []
        for r in self.results:
            all_f.extend(r.findings)
        return sorted(all_f, key=lambda f: list(Severity).index(f.severity))

    @property
    def health_score(self) -> int:
        return max(0, 100 - sum(_DEDUCTIONS[f.severity] for f in self.findings))

    @property
    def score_label(self) -> str:
        s = self.health_score
        return "HEALTHY" if s >= 90 else "FAIR" if s >= 70 else "NEEDS ATTENTION"

    def counts(self) -> dict[str, int]:
        c = {s.value: 0 for s in Severity}
        for f in self.findings:
            c[f.severity.value] += 1
        return c
