from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class QueryRecord:
    """Single slow query log entry"""
    timestamp: datetime
    op_type: str  # command | update | remove
    command_op: str  # find | aggregate | getMore | insert | update | delete | commitTransaction
    ns: str  # database.collection
    db: str
    collection: str
    query_hash: Optional[str]  # None for getMore, insert, commitTransaction, WRITE-layer
    plan_cache_key: Optional[str]
    app_name: Optional[str]
    remote_ip: str
    plan_summary: Optional[str]
    raw_command: dict
    duration_ms: int
    keys_examined: Optional[int]
    docs_examined: Optional[int]
    num_yields: int
    n_returned: Optional[int]
    reslen: Optional[int]


@dataclass
class MetricStats:
    """Statistics for a single metric across a group"""
    values: list[int | float] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.values)

    @property
    def sum(self) -> int | float:
        return sum(self.values) if self.values else 0

    @property
    def avg(self) -> float:
        return self.sum / self.count if self.count else 0

    @property
    def min(self) -> int | float | None:
        return min(self.values) if self.values else None

    @property
    def max(self) -> int | float | None:
        return max(self.values) if self.values else None

    def percentile(self, p: float) -> int | float | None:
        """Return p-th percentile (0-100)"""
        if not self.values:
            return None
        sorted_vals = sorted(self.values)
        idx = int(len(sorted_vals) * p / 100)
        idx = min(idx, len(sorted_vals) - 1)
        return sorted_vals[idx]


@dataclass
class Stats:
    """Aggregated statistics for a group"""
    count: int = 0
    metrics: dict[str, MetricStats] = field(default_factory=dict)

    def add_metric_value(self, metric_name: str, value: int | float | None) -> None:
        """Add a value to a metric"""
        if value is None:
            return
        if metric_name not in self.metrics:
            self.metrics[metric_name] = MetricStats()
        self.metrics[metric_name].values.append(value)

    def get_metric(self, metric_name: str) -> MetricStats:
        """Get metric stats, or empty if not present"""
        return self.metrics.get(metric_name, MetricStats())
