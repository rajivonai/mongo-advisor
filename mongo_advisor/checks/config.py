from __future__ import annotations
from pymongo import MongoClient
from ..models import CheckResult, Severity
from ..connection import server_status

def check_config(client: MongoClient) -> CheckResult:
    result = CheckResult(name="config")

    try:
        ss = server_status(client)
    except Exception as exc:
        result.skipped = True
        result.skip_reason = str(exc)
        return result

    # Storage engine
    storage = ss.get("storageEngine", {})
    engine  = storage.get("name", "unknown")
    if engine != "wiredTiger":
        result.add(Severity.WARNING,
            title=f"Storage engine: {engine} (recommend wiredTiger)",
            detail=f"WiredTiger is the default and most performant storage engine in MongoDB 4+.",
            recommendation="Migrate to WiredTiger (requires mongodump/mongorestore).",
            engine=engine)

    # Journaling
    dur = ss.get("dur", {})
    if not dur and engine == "wiredTiger":
        # WiredTiger journaling can't be easily detected from serverStatus alone
        pass

    # Check write concern from hello command
    try:
        hello = client.admin.command("hello")
        tags  = hello.get("tags", {})
        if not hello.get("setName"):
            result.add(Severity.WARNING,
                title="Not running as replica set (no setName in hello)",
                detail="Standalone MongoDB has no automatic failover. Write concern w:1 provides no durability against node failure.",
                recommendation="Convert to at minimum a 3-member replica set for production use.")
    except Exception:
        pass

    # Connections limit
    conns = ss.get("connections", {})
    available = conns.get("available", 0)
    current   = conns.get("current", 0)
    max_conns = current + available
    if max_conns < 1000:
        result.add(Severity.INFO,
            title=f"maxIncomingConnections = {max_conns} (low for high-concurrency apps)",
            detail=f"Current max is {max_conns}. High-concurrency microservice architectures may need 5,000+.",
            recommendation="In mongod.conf:\n  net:\n    maxIncomingConnections: 10000",
            max_conns=max_conns)

    # Profiling disabled (INFO)
    profiling_disabled = True
    for db_name in client.list_database_names():
        if db_name in ("admin", "local", "config"):
            continue
        try:
            lvl = client[db_name].command("profile", -1)
            if lvl.get("was", 0) > 0:
                profiling_disabled = False
                break
        except Exception:
            pass
    if profiling_disabled:
        result.add(Severity.INFO,
            title="Database profiling is disabled on all databases",
            detail="Without profiling, slow query history is unavailable. Only currentOp() shows live slow ops.",
            recommendation=(
                "Enable slow op profiling (logs ops > 100ms):\n"
                "  db.setProfilingLevel(1, {slowms: 100})\n"
                "Note: profiling has write overhead — use 1 (slow only), not 2 (all ops)."
            ))

    return result
