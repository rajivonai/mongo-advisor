from .indexes     import check_indexes
from .replication import check_replication
from .connections import check_connections
from .slow_ops    import check_slow_ops
from .collections import check_collections
from .config      import check_config

ALL_CHECKS = {
    "indexes":     check_indexes,
    "replication": check_replication,
    "connections": check_connections,
    "slow_ops":    check_slow_ops,
    "collections": check_collections,
    "config":      check_config,
}
