"""Textual TUI for MongoDB Slow Query Analyzer"""

from datetime import datetime
from typing import Dict, Tuple

from textual.app import ComposeResult
from textual.containers import Container, Vertical
from textual.widgets import Header, Footer, Static, DataTable
from textual.binding import Binding

from .models import Stats
from .aggregator import Aggregator


class StatsView(Static):
    """Display stats as formatted text"""

    DEFAULT_CSS = """
    StatsView {
        width: 100%;
        height: 1fr;
        overflow: auto;
        padding: 1;
    }
    """

    def __init__(self, aggregator: Aggregator, view_type: str = "shape"):
        super().__init__()
        self.aggregator = aggregator
        self.view_type = view_type

    def render(self) -> str:
        lines = []

        if self.view_type == "shape":
            stats_dict = self.aggregator.get_shape_stats()
            lines.append("BY QUERY SHAPE (ns + queryHash)")
            lines.append("─" * 100)
            lines.append(f"{'Namespace':<35} {'Hash':<12} {'Count':>8} {'p50ms':>8} {'p90ms':>8} {'max':>8}")
            lines.append("─" * 100)

            for (ns, qhash), stats in sorted(
                stats_dict.items(),
                key=lambda x: x[1].count,
                reverse=True,
            )[:30]:
                dur = stats.get_metric("durationMillis")
                p50 = dur.percentile(50) or 0
                p90 = dur.percentile(90) or 0
                mx = dur.max or 0
                qh = qhash[:12] if qhash else "-"
                lines.append(f"{ns:<35} {qh:<12} {stats.count:>8} {p50:>8.0f} {p90:>8.0f} {mx:>8.0f}")

        elif self.view_type == "ip":
            stats_dict = self.aggregator.get_ip_stats()
            lines.append("BY REMOTE IP")
            lines.append("─" * 100)
            lines.append(f"{'IP':<20} {'Count':>8} {'p50ms':>8} {'p90ms':>8} {'max':>8}")
            lines.append("─" * 100)

            for ip, stats in sorted(
                stats_dict.items(),
                key=lambda x: x[1].count,
                reverse=True,
            )[:30]:
                dur = stats.get_metric("durationMillis")
                p50 = dur.percentile(50) or 0
                p90 = dur.percentile(90) or 0
                mx = dur.max or 0
                lines.append(f"{ip:<20} {stats.count:>8} {p50:>8.0f} {p90:>8.0f} {mx:>8.0f}")

        elif self.view_type == "ns":
            stats_dict = self.aggregator.get_ns_stats()
            lines.append("BY NAMESPACE")
            lines.append("─" * 100)
            lines.append(f"{'Namespace':<40} {'Count':>8} {'p50ms':>8} {'p90ms':>8} {'max':>8}")
            lines.append("─" * 100)

            for ns, stats in sorted(
                stats_dict.items(),
                key=lambda x: x[1].count,
                reverse=True,
            )[:30]:
                dur = stats.get_metric("durationMillis")
                p50 = dur.percentile(50) or 0
                p90 = dur.percentile(90) or 0
                mx = dur.max or 0
                lines.append(f"{ns:<40} {stats.count:>8} {p50:>8.0f} {p90:>8.0f} {mx:>8.0f}")

        elif self.view_type == "time":
            stats_dict = self.aggregator.get_time_stats()
            lines.append("BY TIME")
            lines.append("─" * 100)
            lines.append(f"{'Bucket':<25} {'Count':>8} {'p50ms':>8} {'p90ms':>8} {'max':>8} {'avg':>8}")
            lines.append("─" * 100)

            for bucket, stats in sorted(stats_dict.items())[-30:]:
                dur = stats.get_metric("durationMillis")
                p50 = dur.percentile(50) or 0
                p90 = dur.percentile(90) or 0
                mx = dur.max or 0
                avg = dur.avg
                lines.append(f"{bucket.isoformat()[:19]:<25} {stats.count:>8} {p50:>8.0f} {p90:>8.0f} {mx:>8.0f} {avg:>8.0f}")

        return "\n".join(lines)


class AnalyzerApp:
    """TUI application wrapper using Textual"""

    def __init__(self, aggregator: Aggregator):
        self.aggregator = aggregator

    def run(self):
        """Run the TUI app"""
        from textual.app import App

        class MongoAnalyzerApp(App):
            """Main TUI application"""

            CSS = """
            Screen {
                layout: vertical;
            }

            #summary {
                height: 4;
                border: solid $accent;
                padding: 1;
            }

            #tabs {
                height: 1;
            }

            #view {
                height: 1fr;
            }
            """

            BINDINGS = [
                Binding("q", "quit", "Quit"),
                Binding("1", "view_shape", "Shape"),
                Binding("2", "view_ip", "IP"),
                Binding("3", "view_ns", "NS"),
                Binding("4", "view_time", "Time"),
            ]

            def compose(self) -> ComposeResult:
                yield Header()

                summary_text = f"Total Records: {len(self.app_aggregator.records):,}"
                if self.app_aggregator.records:
                    start = min(r.timestamp for r in self.app_aggregator.records)
                    end = max(r.timestamp for r in self.app_aggregator.records)
                    summary_text += f" | Period: {start.isoformat()[:19]} to {end.isoformat()[:19]}"

                yield Static(f"[1] Shape  [2] IP  [3] NS  [4] Time  [q] Quit", id="tabs")
                yield Static(summary_text, id="summary")

                self.current_view = StatsView(self.app_aggregator, "shape")
                yield self.current_view

                yield Footer()

            def action_view_shape(self) -> None:
                self.current_view.view_type = "shape"
                self.current_view.update(self.current_view.render())

            def action_view_ip(self) -> None:
                self.current_view.view_type = "ip"
                self.current_view.update(self.current_view.render())

            def action_view_ns(self) -> None:
                self.current_view.view_type = "ns"
                self.current_view.update(self.current_view.render())

            def action_view_time(self) -> None:
                self.current_view.view_type = "time"
                self.current_view.update(self.current_view.render())

        app = MongoAnalyzerApp()
        app.app_aggregator = self.aggregator
        app.run()
