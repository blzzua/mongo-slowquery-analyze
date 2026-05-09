from datetime import datetime
from typing import Dict, Tuple, Optional
from rich.console import Console
from rich.table import Table
from .models import Stats


class DisplayFormatter:
    """Format and display aggregation results with Rich"""

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console(width=160)
        
    def format_number(self, value: Optional[int | float]) -> str:
        """Format number with thousands separator"""
        if value is None:
            return "-"
        if isinstance(value, float):
            return f"{value:,.2f}"
        return f"{value:,}"

    def display_shape_stats(
        self,
        stats_dict: Dict[Tuple, Stats],
        limit: Optional[int] = None,
        sort_by: str = "count",
        sort_desc: bool = True,
    ) -> None:
        """Display stats grouped by (ns, queryHash)"""
        table = Table(title="By Query Shape (ns + queryHash)", width=160, padding=(0, 1))

        table.add_column("Namespace", style="cyan", no_wrap=True)
        table.add_column("Hash", style="magenta")
        table.add_column("Cnt", justify="right")
        table.add_column("p50", justify="right")
        table.add_column("p90", justify="right")
        table.add_column("max", justify="right")
        table.add_column("Docs", justify="right")
        table.add_column("Yield", justify="right")

        # Sort items
        sorted_items = self._sort_stats(stats_dict, sort_by, sort_desc)
        if limit:
            sorted_items = sorted_items[:limit]

        for (ns, qhash), stats in sorted_items:
            dur_metric = stats.get_metric("durationMillis")
            docs_metric = stats.get_metric("docsExamined")
            yields_metric = stats.get_metric("numYields")

            p50_dur = dur_metric.percentile(50) or 0
            p90_dur = dur_metric.percentile(90) or 0
            max_dur = dur_metric.max or 0

            table.add_row(
                ns,
                qhash[:8] if qhash else "-",
                self.format_number(stats.count),
                self.format_number(p50_dur),
                self.format_number(p90_dur),
                self.format_number(max_dur),
                self.format_number(docs_metric.sum),
                self.format_number(yields_metric.avg),
            )

        self.console.print(table)

    def display_ip_stats(
        self,
        stats_dict: Dict[str, Stats],
        limit: Optional[int] = None,
        sort_by: str = "count",
        sort_desc: bool = True,
    ) -> None:
        """Display stats grouped by IP"""
        table = Table(title="By Remote IP", width=160, padding=(0, 1))

        table.add_column("IP", style="cyan")
        table.add_column("Cnt", justify="right")
        table.add_column("p50", justify="right")
        table.add_column("p90", justify="right")
        table.add_column("max", justify="right")
        table.add_column("Keys", justify="right")
        table.add_column("Yield", justify="right")

        sorted_items = self._sort_stats(stats_dict, sort_by, sort_desc)
        if limit:
            sorted_items = sorted_items[:limit]

        for ip, stats in sorted_items:
            dur_metric = stats.get_metric("durationMillis")
            keys_metric = stats.get_metric("keysExamined")
            yields_metric = stats.get_metric("numYields")

            p50_dur = dur_metric.percentile(50) or 0
            p90_dur = dur_metric.percentile(90) or 0
            max_dur = dur_metric.max or 0

            table.add_row(
                ip,
                self.format_number(stats.count),
                self.format_number(p50_dur),
                self.format_number(p90_dur),
                self.format_number(max_dur),
                self.format_number(keys_metric.sum),
                self.format_number(yields_metric.avg),
            )

        self.console.print(table)

    def display_ns_stats(
        self,
        stats_dict: Dict[str, Stats],
        limit: Optional[int] = None,
        sort_by: str = "count",
        sort_desc: bool = True,
    ) -> None:
        """Display stats grouped by namespace"""
        table = Table(title="By Namespace", width=160, padding=(0, 1))

        table.add_column("Namespace", style="cyan", no_wrap=True)
        table.add_column("Cnt", justify="right")
        table.add_column("p50", justify="right")
        table.add_column("p90", justify="right")
        table.add_column("max", justify="right")
        table.add_column("Docs", justify="right")
        table.add_column("Yield", justify="right")

        sorted_items = self._sort_stats(stats_dict, sort_by, sort_desc)
        if limit:
            sorted_items = sorted_items[:limit]

        for ns, stats in sorted_items:
            dur_metric = stats.get_metric("durationMillis")
            docs_metric = stats.get_metric("docsExamined")
            yields_metric = stats.get_metric("numYields")

            p50_dur = dur_metric.percentile(50) or 0
            p90_dur = dur_metric.percentile(90) or 0
            max_dur = dur_metric.max or 0

            table.add_row(
                ns,
                self.format_number(stats.count),
                self.format_number(p50_dur),
                self.format_number(p90_dur),
                self.format_number(max_dur),
                self.format_number(docs_metric.sum),
                self.format_number(yields_metric.avg),
            )

        self.console.print(table)

    def display_time_stats(
        self,
        stats_dict: Dict[datetime, Stats],
        limit: Optional[int] = None,
    ) -> None:
        """Display stats grouped by time"""
        table = Table(title="By Time", width=160, padding=(0, 1))

        table.add_column("Bucket", style="cyan")
        table.add_column("Cnt", justify="right")
        table.add_column("p50", justify="right")
        table.add_column("p90", justify="right")
        table.add_column("max", justify="right")
        table.add_column("avg", justify="right")

        sorted_items = sorted(stats_dict.items(), key=lambda x: x[0])
        if limit:
            sorted_items = sorted_items[-limit:]

        for bucket, stats in sorted_items:
            dur_metric = stats.get_metric("durationMillis")

            p50_dur = dur_metric.percentile(50) or 0
            p90_dur = dur_metric.percentile(90) or 0
            max_dur = dur_metric.max or 0

            table.add_row(
                bucket.isoformat()[:19],
                self.format_number(stats.count),
                self.format_number(p50_dur),
                self.format_number(p90_dur),
                self.format_number(max_dur),
                self.format_number(dur_metric.avg),
            )

        self.console.print(table)

    def display_summary(self, total_records: int, time_span: Optional[Tuple] = None):
        """Display summary info"""
        table = Table(title="Summary", width=160)
        table.add_column("Metric", width=30)
        table.add_column("Value", width=128)
        table.add_row("Total Records", self.format_number(total_records))
        if time_span:
            start, end = time_span
            table.add_row("Time Span", f"{start} to {end}")
        self.console.print(table)

    @staticmethod
    def _sort_stats(
        stats_dict: Dict, sort_by: str = "count", sort_desc: bool = True
    ) -> list[Tuple]:
        """Sort stats by a metric"""
        if sort_by == "count":
            key_fn = lambda x: x[1].count
        elif sort_by == "p50":
            key_fn = lambda x: x[1].get_metric("durationMillis").percentile(50) or 0
        elif sort_by == "p90":
            key_fn = lambda x: x[1].get_metric("durationMillis").percentile(90) or 0
        elif sort_by == "max":
            key_fn = lambda x: x[1].get_metric("durationMillis").max or 0
        elif sort_by == "avg":
            key_fn = lambda x: x[1].get_metric("durationMillis").avg
        else:
            key_fn = lambda x: x[1].count

        return sorted(stats_dict.items(), key=key_fn, reverse=sort_desc)
