from datetime import datetime, timedelta
from typing import Optional, Dict, Tuple
from collections import defaultdict
from .models import QueryRecord, Stats


class Aggregator:
    """Groups QueryRecords and computes statistics"""

    def __init__(self):
        self.records: list[QueryRecord] = []
        self.by_shape: Dict[Tuple, Stats] = {}
        self.by_ip: Dict[str, Stats] = {}
        self.by_ns: Dict[str, Stats] = {}
        self.by_app: Dict[str, Stats] = {}
        self.by_time: Dict[datetime, Stats] = {}
        self.time_bucket_seconds = 60  # default: 1 minute
        self.shape_examples: Dict[Tuple, QueryRecord] = {}

    def add_record(self, record: QueryRecord) -> None:
        """Add a record to aggregation"""
        self.records.append(record)

    def compute(self) -> None:
        """Compute all aggregations"""
        self.by_shape.clear()
        self.by_ip.clear()
        self.by_ns.clear()
        self.by_app.clear()
        self.by_time.clear()
        self.shape_examples.clear()

        for record in self.records:
            # By shape: (ns, queryHash) tuple
            shape_key = (record.ns, record.query_hash or "")
            if shape_key not in self.by_shape:
                self.shape_examples[shape_key] = record
            self._add_to_group(self.by_shape, shape_key, record)

            # By IP
            self._add_to_group(self.by_ip, record.remote_ip, record)

            # By namespace
            self._add_to_group(self.by_ns, record.ns, record)

            # By app
            if record.app_name:
                self._add_to_group(self.by_app, record.app_name, record)

            # By time bucket
            bucket = self._time_bucket(record.timestamp)
            self._add_to_group(self.by_time, bucket, record)

    def set_time_bucket(self, bucket_type: str) -> None:
        """Set time bucket duration: minute|hour|day"""
        if bucket_type == "minute":
            self.time_bucket_seconds = 60
        elif bucket_type == "hour":
            self.time_bucket_seconds = 3600
        elif bucket_type == "day":
            self.time_bucket_seconds = 86400

    def _time_bucket(self, dt: datetime) -> datetime:
        """Truncate datetime to bucket boundary"""
        ts = dt.timestamp()
        bucket_ts = (int(ts) // self.time_bucket_seconds) * self.time_bucket_seconds
        return datetime.fromtimestamp(bucket_ts, tz=dt.tzinfo)

    def _add_to_group(
        self,
        groups: Dict,
        key,
        record: QueryRecord,
    ) -> None:
        """Add record metrics to a group"""
        if key not in groups:
            groups[key] = Stats()

        stats = groups[key]
        stats.count += 1

        # Add metric values
        stats.add_metric_value("durationMillis", record.duration_ms)
        stats.add_metric_value("keysExamined", record.keys_examined)
        stats.add_metric_value("docsExamined", record.docs_examined)
        stats.add_metric_value("numYields", record.num_yields)
        stats.add_metric_value("nreturned", record.n_returned)
        stats.add_metric_value("reslen", record.reslen)

    def get_shape_stats(self) -> Dict[Tuple, Stats]:
        """Get (ns, queryHash) grouped stats"""
        return self.by_shape

    def get_ip_stats(self) -> Dict[str, Stats]:
        """Get IP-grouped stats"""
        return self.by_ip

    def get_ns_stats(self) -> Dict[str, Stats]:
        """Get namespace-grouped stats"""
        return self.by_ns

    def get_app_stats(self) -> Dict[str, Stats]:
        """Get appName-grouped stats"""
        return self.by_app

    def get_time_stats(self) -> Dict[datetime, Stats]:
        """Get time-bucketed stats"""
        return self.by_time

    def filter_records(
        self,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
        ns_filter: Optional[str] = None,
        ip_filter: Optional[str] = None,
        app_filter: Optional[str] = None,
        op_filter: Optional[str] = None,
        min_duration: Optional[int] = None,
    ) -> list[QueryRecord]:
        """Filter records and return matching subset"""
        result = []
        for record in self.records:
            if from_time and record.timestamp < from_time:
                continue
            if to_time and record.timestamp > to_time:
                continue
            if ns_filter and ns_filter not in record.ns:
                continue
            if ip_filter and record.remote_ip != ip_filter:
                continue
            if app_filter and (
                not record.app_name or app_filter not in record.app_name
            ):
                continue
            if op_filter and record.command_op != op_filter:
                continue
            if min_duration and record.duration_ms < min_duration:
                continue
            result.append(record)
        return result
