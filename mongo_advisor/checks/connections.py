from __future__ import annotations
from pymongo import MongoClient
from ..models import CheckResult, Severity
from ..connection import server_status

def check_connections(client: MongoClient) -> CheckResult:
    result = CheckResult(name="connections")

    ss = server_status(client)
    conns = ss.get("connections", {})
    current   = conns.get("current", 0)
    available = conns.get("available", 0)
    total     = current + available
    pct       = round(100.0 * current / total, 1) if total else 0

    if pct >= 90:
        result.add(Severity.CRITICAL,
            title=f"Connection saturation: {current}/{total} ({pct}%)",
            detail=f"{current} active connections out of {total} max. New connections will be refused.",
            recommendation=(
                "Short-term: increase maxIncomingConnections in mongod.conf.\n"
                "Long-term: add a connection pooler (mongos, or tune driver pool sizes).\n"
                "  net:\n    maxIncomingConnections: 20000"
            ), current=current, total=total, pct=pct)
    elif pct >= 75:
        result.add(Severity.WARNING,
            title=f"High connection usage: {current}/{total} ({pct}%)",
            detail=f"{pct}% of connections in use.",
            recommendation="Review driver connection pool sizes. Consider reducing pool size per application instance.",
            current=current, total=total, pct=pct)
    else:
        result.add(Severity.INFO,
            title=f"Connections: {current}/{total} ({pct}%)",
            detail="Connection usage is within healthy range.",
            recommendation="No action needed.",
            current=current, total=total, pct=pct)

    return result
