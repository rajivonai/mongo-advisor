from __future__ import annotations
from pymongo import MongoClient
from ..models import CheckResult, Severity
from ..connection import rs_status

def check_replication(client: MongoClient) -> CheckResult:
    result = CheckResult(name="replication")

    rs = rs_status(client)
    if rs is None:
        result.add(Severity.INFO,
            title="Not running as a replica set",
            detail="This instance is standalone. For production, always use a replica set.",
            recommendation="Convert to replica set: rs.initiate()")
        return result

    rs_name = rs.get("set", "unknown")
    members = rs.get("members", [])

    primary = next((m for m in members if m.get("stateStr") == "PRIMARY"), None)
    if not primary:
        result.add(Severity.CRITICAL,
            title=f"Replica set `{rs_name}`: NO PRIMARY",
            detail="No primary elected. Writes are blocked. The replica set may be in the middle of an election.",
            recommendation="Check: rs.status() — look for members in STARTUP/ROLLBACK state. Ensure majority of members are reachable.")

    for m in members:
        name   = m.get("name", "?")
        state  = m.get("stateStr", "?")
        health = m.get("health", 1)

        if health != 1:
            result.add(Severity.CRITICAL,
                title=f"Member {name} is unhealthy (health={health}, state={state})",
                detail=f"Replica set member {name} is not reporting healthy.",
                recommendation="Check: rs.status() and inspect the member's mongod logs.",
                member=name, state=state)
            continue

        if state not in ("PRIMARY", "SECONDARY", "ARBITER"):
            result.add(Severity.WARNING,
                title=f"Member {name} in unexpected state: {state}",
                detail=f"Expected PRIMARY, SECONDARY, or ARBITER. State '{state}' may indicate a problem.",
                recommendation="Monitor rs.status() — if state persists, check logs on that member.",
                member=name, state=state)

        # Replication lag (compare optimeDate to primary's optimeDate)
        if state == "SECONDARY" and primary:
            primary_optime = primary.get("optimeDate")
            member_optime  = m.get("optimeDate")
            if primary_optime and member_optime:
                lag_secs = (primary_optime - member_optime).total_seconds()
                if lag_secs > 300:
                    result.add(Severity.CRITICAL,
                        title=f"Replica lag: {name} is {int(lag_secs)}s behind primary",
                        detail=f"Secondary {name} is {int(lag_secs)}s ({int(lag_secs)//60}min) behind the primary.",
                        recommendation=(
                            "Check for:\n"
                            "  1. Long-running operations blocking apply (db.currentOp())\n"
                            "  2. Network/disk I/O bottleneck on the secondary\n"
                            "  3. Oplog too small (check rs.printReplicationInfo())"
                        ), member=name, lag_secs=int(lag_secs))
                elif lag_secs > 30:
                    result.add(Severity.WARNING,
                        title=f"Replica lag: {name} is {int(lag_secs)}s behind",
                        detail=f"Secondary {name} may be falling behind under current write load.",
                        recommendation="Monitor trend. Run rs.printSlaveReplicationInfo() for details.",
                        member=name, lag_secs=int(lag_secs))

    # Oplog window
    try:
        local_db = client["local"]
        oplog = local_db["oplog.rs"]
        first = oplog.find_one(sort=[("$natural", 1)])
        last  = oplog.find_one(sort=[("$natural", -1)])
        if first and last:
            first_ts = first["ts"].as_datetime()
            last_ts  = last["ts"].as_datetime()
            window_hours = (last_ts - first_ts).total_seconds() / 3600
            if window_hours < 24:
                result.add(Severity.WARNING,
                    title=f"Oplog window: {window_hours:.1f}h (< 24h)",
                    detail=f"Oplog covers only {window_hours:.1f} hours. Short oplog windows make point-in-time recovery and replica resync risky.",
                    recommendation=(
                        "Increase oplog size:\n"
                        "  db.adminCommand({replSetResizeOplog: 1, size: 51200})  # 50GB in MB\n"
                        "AWS DocumentDB: increase storage."
                    ), window_hours=round(window_hours, 1))
    except Exception:
        pass

    return result
