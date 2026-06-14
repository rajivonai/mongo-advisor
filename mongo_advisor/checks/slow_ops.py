from __future__ import annotations
from pymongo import MongoClient
from ..models import CheckResult, Severity

def check_slow_ops(client: MongoClient) -> CheckResult:
    result = CheckResult(name="slow_ops")

    # Current operations running > 1s
    try:
        current_op = client.admin.command(
            "currentOp", True,
            filter={"active": True, "secs_running": {"$gte": 1},
                    "op": {"$nin": ["none", ""]}}
        )
    except Exception as exc:
        result.skipped = True
        result.skip_reason = str(exc)
        return result

    ops = current_op.get("inprog", [])
    for op in ops[:10]:
        secs   = op.get("secs_running", 0)
        op_id  = op.get("opid", "?")
        op_type = op.get("op", "?")
        ns     = op.get("ns", "?")
        query  = str(op.get("command", op.get("query", {})))[:200]

        sev = Severity.CRITICAL if secs >= 60 else Severity.WARNING
        result.add(sev,
            title=f"Long-running op {op_id}: {op_type} on {ns} ({secs}s)",
            detail=f"Operation running for {secs}s: {query}",
            recommendation=(
                f"Kill if needed: db.killOp({op_id})\n"
                "Investigate: db.currentOp({'opid': " + str(op_id) + "})"
            ), opid=op_id, secs=secs, ns=ns)

    # Check if profiling is enabled and has recent slow ops
    for db_name in client.list_database_names():
        if db_name in ("admin", "local", "config"):
            continue
        db = client[db_name]
        try:
            level = db.command("profile", -1)
            if level.get("was", 0) > 0:
                slow = list(db["system.profile"].find(
                    {"millis": {"$gte": 500}},
                    sort=[("ts", -1)], limit=3
                ))
                for s in slow:
                    ns  = s.get("ns", "?")
                    ms  = s.get("millis", 0)
                    op  = s.get("op", "?")
                    cmd = str(s.get("command", s.get("query", {})))[:150]
                    result.add(Severity.WARNING,
                        title=f"{db_name}: slow {op} on {ns} ({ms}ms)",
                        detail=f"From system.profile: {cmd}",
                        recommendation="Run explain() on this query to find missing indexes.",
                        db=db_name, ns=ns, ms=ms)
        except Exception:
            pass

    if not ops and not result.findings:
        result.add(Severity.INFO,
            title="No long-running operations detected",
            detail="No operations running > 1s at the time of this check.",
            recommendation="Enable profiling for slow op history: db.setProfilingLevel(1, {slowms: 100})")

    return result
