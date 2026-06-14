from __future__ import annotations
from pymongo import MongoClient
from ..models import CheckResult, Severity
from ..connection import server_status

def check_collections(client: MongoClient) -> CheckResult:
    result = CheckResult(name="collections")

    # WiredTiger cache pressure
    try:
        ss = server_status(client)
        wt = ss.get("wiredTiger", {})
        cache = wt.get("cache", {})
        used  = cache.get("bytes currently in the cache", 0)
        total = cache.get("maximum bytes configured", 1)
        dirty = cache.get("tracked dirty bytes in the cache", 0)
        evictions = cache.get("unmodified pages evicted", 0)

        cache_pct  = round(100.0 * used  / total, 1) if total else 0
        dirty_pct  = round(100.0 * dirty / total, 1) if total else 0

        if cache_pct >= 95:
            result.add(Severity.CRITICAL,
                title=f"WiredTiger cache {cache_pct}% full ({used//1024//1024}MB / {total//1024//1024}MB)",
                detail=f"Cache nearly exhausted. Dirty pages: {dirty_pct}%. This causes forced evictions and I/O spikes.",
                recommendation=(
                    "Increase wiredTigerCacheSizeGB in mongod.conf (default is 50% of RAM - 1GB):\n"
                    "  storage:\n    wiredTiger:\n      engineConfig:\n        cacheSizeGB: 8\n"
                    "Or reduce working set size (archive/TTL old data)."
                ), cache_pct=cache_pct, dirty_pct=dirty_pct)
        elif cache_pct >= 80:
            result.add(Severity.WARNING,
                title=f"WiredTiger cache {cache_pct}% full",
                detail=f"Cache usage is elevated. Dirty pages: {dirty_pct}%.",
                recommendation="Monitor. If sustained above 80%, increase wiredTigerCacheSizeGB.",
                cache_pct=cache_pct)
    except Exception:
        pass

    # Largest collections
    for db_name in client.list_database_names():
        if db_name in ("admin", "local", "config"):
            continue
        db = client[db_name]
        try:
            for coll_name in db.list_collection_names():
                stats = db.command("collStats", coll_name)
                size_mb = stats.get("size", 0) / 1024 / 1024
                count   = stats.get("count", 0)
                avg_doc = stats.get("avgObjSize", 0)
                if size_mb > 5000:
                    result.add(Severity.INFO,
                        title=f"{db_name}.{coll_name}: {size_mb:.0f}MB ({count:,} docs)",
                        detail=f"Large collection. Avg doc size: {avg_doc} bytes.",
                        recommendation=(
                            "Consider:\n"
                            "  - TTL index for time-series data\n"
                            "  - Archiving old documents\n"
                            "  - Sharding if write throughput is high"
                        ), db=db_name, collection=coll_name, size_mb=round(size_mb, 1))
        except Exception:
            pass

    return result
