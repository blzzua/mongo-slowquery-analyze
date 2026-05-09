"""Textual TUI for MongoDB Slow Query Analyzer — DataTable version"""

import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict

from textual.app import ComposeResult
from textual.screen import ModalScreen
from textual.widgets import Header, Footer, Static, DataTable
from textual.binding import Binding
from textual.containers import ScrollableContainer, Container

from .aggregator import Aggregator
from .models import QueryRecord


def _parse_num(v: str) -> float:
    """Parse formatted number string back to float for sorting."""
    try:
        return float(str(v).replace(",", ""))
    except (ValueError, AttributeError, TypeError):
        return -1.0


def _copy_to_clipboard(text: str) -> str | None:
    """Copy text to clipboard. Returns None on success, or fallback path on failure."""
    for cmd in (
        ["xclip", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--input"],
        ["wl-copy"],
    ):
        try:
            subprocess.run(cmd, input=text.encode(), check=True,
                           capture_output=True, timeout=2)
            return None
        except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
            continue
    path = "/tmp/mqa_query.json"
    Path(path).write_text(text)
    return path


class QueryDetailModal(ModalScreen):
    """Modal showing full query command + plan for a shape, with navigation"""

    BINDINGS = [
        Binding("c", "copy_query", "Copy query"),
        Binding("p", "copy_plan_query", "Copy plan+query"),
        Binding("left", "prev_query", "Previous"),
        Binding("right", "next_query", "Next"),
        Binding("escape", "dismiss", "Close"),
        Binding("q", "dismiss", "Close"),
    ]

    CSS = """
    QueryDetailModal {
        align: center middle;
    }

    #modal_container {
        width: 90%;
        height: 90%;
        background: $surface;
        border: solid $accent;
        padding: 0;
    }

    #modal_header {
        height: auto;
        padding: 1 2;
        background: $boost;
        border-bottom: solid $accent;
    }

    #modal_body {
        height: 1fr;
        padding: 0 1;
    }

    #modal_footer {
        height: 1;
        padding: 0 2;
        background: $boost;
        border-top: solid $accent;
        color: $text-muted;
    }

    #modal_status {
        height: 1;
        padding: 0 2;
        background: $success;
        color: $text;
        display: none;
    }
    """

    def __init__(self, queries: list[QueryRecord], index: int = 0, **kwargs):
        super().__init__(**kwargs)
        self._queries = queries
        self._idx = index
        self._status_timer = None

    def _make_header(self, r: QueryRecord, idx: int, total: int) -> str:
        plan = r.plan_summary or "-"
        app = r.app_name or "-"
        qhash = (r.query_hash or "")[:8] or "-"
        counter = f"[bold]{idx + 1}/{total}[/bold]"
        return (
            f"[bold]Namespace:[/bold] {r.ns}  "
            f"[bold]Op:[/bold] {r.command_op}  "
            f"[bold]Hash:[/bold] {qhash}  "
            f"{counter}  [dim]\\[Esc] Close[/dim]\n"
            f"[bold]Plan:[/bold] {plan}  "
            f"[bold]App:[/bold] {app}"
        )

    def compose(self) -> ComposeResult:
        r = self._queries[self._idx]
        header_text = self._make_header(r, self._idx, len(self._queries))
        query_json = json.dumps(r.raw_command, indent=2, default=str)

        with Container(id="modal_container"):
            yield Static(header_text, id="modal_header")
            with ScrollableContainer(id="modal_body"):
                yield Static(query_json, id="modal_content")
            yield Static("", id="modal_status")
            yield Static(
                "[c] Copy query  [p] Copy plan+query  [←/→] Prev/Next  [Esc/q] Close",
                id="modal_footer",
            )

    def _update_display(self) -> None:
        r = self._queries[self._idx]
        header = self.query_one("#modal_header")
        content = self.query_one("#modal_content")
        header.update(self._make_header(r, self._idx, len(self._queries)))
        new_json = json.dumps(r.raw_command, indent=2, default=str)
        content.update(new_json)
        content.refresh()

    def _show_status(self, msg: str, error: bool = False) -> None:
        status = self.query_one("#modal_status")
        status.update(msg)
        if error:
            status.styles.background = "red"
        else:
            status.styles.background = "green"
        status.display = True
        self.set_timer(2, lambda: setattr(status, "display", False))

    def action_prev_query(self) -> None:
        if self._idx > 0:
            self._idx -= 1
            self._update_display()

    def action_next_query(self) -> None:
        if self._idx < len(self._queries) - 1:
            self._idx += 1
            self._update_display()

    def action_copy_query(self) -> None:
        text = json.dumps(self._queries[self._idx].raw_command, indent=2, default=str)
        path = _copy_to_clipboard(text)
        if path is None:
            self._show_status("Copied to clipboard")
        else:
            self._show_status(f"Saved to {path}", error=True)

    def action_copy_plan_query(self) -> None:
        r = self._queries[self._idx]
        payload = {
            "planSummary": r.plan_summary,
            "command": r.raw_command,
        }
        text = json.dumps(payload, indent=2, default=str)
        path = _copy_to_clipboard(text)
        if path is None:
            self._show_status("Copied plan+query to clipboard")
        else:
            self._show_status(f"Saved to {path}", error=True)


class StatsTable(DataTable):
    """DataTable view for aggregated statistics — scrollable + sortable"""

    def __init__(self, aggregator: Aggregator, view_type: str, **kwargs):
        super().__init__(cursor_type="row", zebra_stripes=True, **kwargs)
        self.aggregator = aggregator
        self.view_type = view_type
        self._sort_col = None
        self._sort_reverse = True

    def on_mount(self) -> None:
        """Populate table when mounted"""
        self.populate()

    def populate(self) -> None:
        """Populate table with data for current view"""
        self.clear(columns=True)
        if self.view_type == "shape":
            self._populate_shape()
        elif self.view_type == "ip":
            self._populate_ip()
        elif self.view_type == "ns":
            self._populate_ns()
        elif self.view_type == "time":
            self._populate_time()

    def _populate_shape(self) -> None:
        """Populate 'by query shape' view"""
        stats_dict = self.aggregator.get_shape_stats()

        max_ns = max((len(ns) for ns, _ in stats_dict.keys()), default=30)
        ns_width = min(max_ns + 2, 100)

        self.add_column("Namespace", width=ns_width, key="ns")
        self.add_column("Hash", key="hash")
        self.add_column("Cnt", key="cnt")
        self.add_column("p50", key="p50")
        self.add_column("p90", key="p90")
        self.add_column("max", key="max")
        self.add_column("Docs", key="docs")
        self.add_column("Yield", key="yield")

        for (ns, qhash), stats in sorted(
            stats_dict.items(), key=lambda x: x[1].count, reverse=True
        ):
            dur = stats.get_metric("durationMillis")
            docs = stats.get_metric("docsExamined")
            yld = stats.get_metric("numYields")

            row_key = f"{ns}|||{qhash}"
            self.add_row(
                ns,
                (qhash or "")[:8],
                f"{stats.count:,}",
                f"{dur.percentile(50) or 0:.0f}",
                f"{dur.percentile(90) or 0:.0f}",
                f"{dur.max or 0:.0f}",
                f"{docs.sum:,.0f}",
                f"{yld.avg:.1f}",
                key=row_key,
            )

    def _populate_ip(self) -> None:
        """Populate 'by IP' view"""
        stats_dict = self.aggregator.get_ip_stats()

        self.add_column("IP", key="ip")
        self.add_column("Cnt", key="cnt")
        self.add_column("p50", key="p50")
        self.add_column("p90", key="p90")
        self.add_column("max", key="max")
        self.add_column("Keys", key="keys")
        self.add_column("Yield", key="yield")

        for ip, stats in sorted(
            stats_dict.items(), key=lambda x: x[1].count, reverse=True
        ):
            dur = stats.get_metric("durationMillis")
            keys = stats.get_metric("keysExamined")
            yld = stats.get_metric("numYields")

            self.add_row(
                ip,
                f"{stats.count:,}",
                f"{dur.percentile(50) or 0:.0f}",
                f"{dur.percentile(90) or 0:.0f}",
                f"{dur.max or 0:.0f}",
                f"{keys.sum:,.0f}",
                f"{yld.avg:.1f}",
            )

    def _populate_ns(self) -> None:
        """Populate 'by namespace' view"""
        stats_dict = self.aggregator.get_ns_stats()

        max_ns = max((len(ns) for ns in stats_dict.keys()), default=30)
        ns_width = min(max_ns + 2, 120)

        self.add_column("Namespace", width=ns_width, key="ns")
        self.add_column("Cnt", key="cnt")
        self.add_column("p50", key="p50")
        self.add_column("p90", key="p90")
        self.add_column("max", key="max")
        self.add_column("Docs", key="docs")
        self.add_column("Yield", key="yield")

        for ns, stats in sorted(
            stats_dict.items(), key=lambda x: x[1].count, reverse=True
        ):
            dur = stats.get_metric("durationMillis")
            docs = stats.get_metric("docsExamined")
            yld = stats.get_metric("numYields")

            self.add_row(
                ns,
                f"{stats.count:,}",
                f"{dur.percentile(50) or 0:.0f}",
                f"{dur.percentile(90) or 0:.0f}",
                f"{dur.max or 0:.0f}",
                f"{docs.sum:,.0f}",
                f"{yld.avg:.1f}",
            )

    def _populate_time(self) -> None:
        """Populate 'by time' view"""
        stats_dict = self.aggregator.get_time_stats()

        self.add_column("Bucket", key="bucket")
        self.add_column("Cnt", key="cnt")
        self.add_column("p50", key="p50")
        self.add_column("p90", key="p90")
        self.add_column("max", key="max")
        self.add_column("avg", key="avg")

        for bucket, stats in sorted(stats_dict.items()):
            dur = stats.get_metric("durationMillis")

            self.add_row(
                bucket.isoformat()[:19],
                f"{stats.count:,}",
                f"{dur.percentile(50) or 0:.0f}",
                f"{dur.percentile(90) or 0:.0f}",
                f"{dur.max or 0:.0f}",
                f"{dur.avg:.1f}",
            )

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        """Handle column header click for sorting"""
        col_key = event.column_key.value

        # Don't sort by text columns
        if col_key in ("ns", "hash", "bucket", "ip"):
            return

        # Toggle reverse if same column, else reset to desc
        if col_key == self._sort_col:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_col = col_key
            self._sort_reverse = True

        self.sort(col_key, key=_parse_num, reverse=self._sort_reverse)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Open detail modal on Enter for shape rows"""
        if self.view_type != "shape":
            return
        row_key = event.row_key.value
        if not row_key or "|||" not in row_key:
            return
        ns, qhash = row_key.split("|||", 1)
        shape_key = (ns, qhash)
        queries = self.aggregator.shape_store.get(shape_key)
        if queries:
            self.app.push_screen(QueryDetailModal(queries))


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

            #title {
                dock: top;
                height: 1;
                padding: 0 1;
                background: $boost;
                color: $text;
                border-bottom: solid $accent;
            }

            #summary {
                height: 3;
                border: solid $accent;
                padding: 1;
            }

            #tabs {
                height: 1;
                padding: 0 1;
            }

            #table_shape, #table_ns, #table_ip, #table_time {
                height: 1fr;
            }

            #table_shape {
                display: block;
            }

            #table_ns, #table_ip, #table_time {
                display: none;
            }
            """

            BINDINGS = [
                Binding("1", "view_shape", "Query Type"),
                Binding("2", "view_ns", "Collection"),
                Binding("3", "view_ip", "IP"),
                Binding("4", "view_time", "Time"),
                Binding("q", "quit", "Quit"),
            ]

            def compose(self) -> ComposeResult:
                yield Header(show_clock=False)
                yield Static("MongoDB Slow Query Analyzer", id="title")

                summary_text = f"Total Records: {len(self.app_aggregator.records):,}"
                if self.app_aggregator.records:
                    start = min(r.timestamp for r in self.app_aggregator.records)
                    end = max(r.timestamp for r in self.app_aggregator.records)
                    summary_text += (
                        f" | Period: {start.isoformat()[:19]} to {end.isoformat()[:19]}"
                    )

                yield Static(summary_text, id="summary")
                yield Static("[1] Query Type  [2] Collection  [3] IP  [4] Time  [q] Quit  [Enter] Detail", id="tabs")

                yield StatsTable(self.app_aggregator, "shape", id="table_shape")
                yield StatsTable(self.app_aggregator, "ns", id="table_ns")
                yield StatsTable(self.app_aggregator, "ip", id="table_ip")
                yield StatsTable(self.app_aggregator, "time", id="table_time")

                yield Footer()

            def _show_tab(self, active_id: str) -> None:
                """Show active tab, hide others"""
                for table_id in ("table_shape", "table_ns", "table_ip", "table_time"):
                    self.query_one(f"#{table_id}").display = (table_id == active_id)

            def action_view_shape(self) -> None:
                self._show_tab("table_shape")

            def action_view_ns(self) -> None:
                self._show_tab("table_ns")

            def action_view_ip(self) -> None:
                self._show_tab("table_ip")

            def action_view_time(self) -> None:
                self._show_tab("table_time")

        app = MongoAnalyzerApp()
        app.app_aggregator = self.aggregator
        app.run()
