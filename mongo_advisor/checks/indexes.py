from __future__ import annotations
from pymongo import MongoClient
from ..models import CheckResult, Severity

def check_indexes(client: MongoClient) -> CheckResult:
    result = CheckResult(name="indexes")

    for db_name in client.list_database_names():
        if db_name in ("admin", "local", "config"):
            continue
        db = client[db_name]
        for coll_name in db.list_collection_names():
            coll = db[coll_name]

            # Unused indexes (accesses.ops == 0, not _id)
            try:
                stats = list(coll.aggregate([{"$indexStats": {}}]))
            except Exception:
                continue

            for idx in stats:
                name = idx.get("name", "")
                if name == "_id_":
                    continue
                ops = idx.get("accesses", {}).get("ops", 0)
                key = str(idx.get("key", {}))
                if ops == 0:
                    result.add(Severity.WARNING,
                        title=f"{db_name}.{coll_name}: unused index `{name}` ({key})",
                        detail=f"Index `{name}` has 0 accesses since last restart. Unused indexes waste storage and slow writes.",
                        recommendation=f"Review and drop if not needed:\n  db.{coll_name}.dropIndex('{name}')",
                        db=db_name, collection=coll_name, index=name, ops=ops)

            # Collections with no non-_id indexes but > 10k docs
            try:
                count = coll.estimated_document_count()
            except Exception:
                count = 0
            non_id_indexes = [s for s in stats if s.get("name") != "_id_"]
            if count > 10000 and not non_id_indexes:
                result.add(Severity.WARNING,
                    title=f"{db_name}.{coll_name}: {count:,} documents, no indexes beyond _id",
                    detail="Queries on this collection will do full collection scans.",
                    recommendation=f"Add an index on frequently queried fields:\n  db.{coll_name}.createIndex({{<field>: 1}})",
                    db=db_name, collection=coll_name, count=count)

    if not result.findings:
        result.add(Severity.INFO,
            title="Index usage looks normal",
            detail="No unused indexes or unindexed large collections found.",
            recommendation="Run after at least 24h of production traffic for accurate $indexStats.")

    return result
