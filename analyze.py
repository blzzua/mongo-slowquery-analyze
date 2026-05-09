#!/usr/bin/env python3
"""MongoDB Slow Query Analyzer - CLI entry point"""

import argparse
import sys
from datetime import datetime
from mqa.parser import parse_file
from mqa.aggregator import Aggregator
from mqa.display import DisplayFormatter


def main():
    parser = argparse.ArgumentParser(
        description="Analyze MongoDB slow query logs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  analyze.py sq-ucp.log
  analyze.py sq-ucp.log --group ip --sort p90 --limit 30
  analyze.py sq-ucp.log --group shape --from 2026-05-09T00:00 --to 2026-05-09T06:00
  analyze.py sq-ucp.log --time-bucket hour

  # Pipe from jq for pre-filtering:
  jq -c 'select(.attr.ns | startswith("Accessories"))' sq-ucp.log | analyze.py -
        """,
    )

    parser.add_argument(
        "file",
        help="Log file path (or - for stdin)",
        nargs="?",
        default="-",
    )

    parser.add_argument(
        "--group",
        choices=["shape", "ip", "ns", "app"],
        default="shape",
        help="Grouping dimension (default: shape)",
    )

    parser.add_argument(
        "--sort",
        choices=["count", "p50", "p90", "max", "avg"],
        default="count",
        help="Sort by metric (default: count)",
    )

    parser.add_argument(
        "--sort-asc",
        action="store_true",
        help="Sort ascending (default: descending)",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Limit results (default: 20)",
    )

    parser.add_argument(
        "--from",
        dest="from_time",
        help="Start time (ISO format: 2026-05-09T00:00:00)",
    )

    parser.add_argument(
        "--to",
        dest="to_time",
        help="End time (ISO format: 2026-05-09T06:00:00)",
    )

    parser.add_argument(
        "--ns",
        dest="ns_filter",
        help="Filter namespace (substring match)",
    )

    parser.add_argument(
        "--ip",
        dest="ip_filter",
        help="Filter by IP address",
    )

    parser.add_argument(
        "--app",
        dest="app_filter",
        help="Filter by appName (substring match)",
    )

    parser.add_argument(
        "--op",
        dest="op_filter",
        help="Filter by command operation (find, aggregate, update, etc.)",
    )

    parser.add_argument(
        "--min-duration",
        type=int,
        help="Minimum duration in milliseconds",
    )

    parser.add_argument(
        "--time-bucket",
        choices=["minute", "hour", "day"],
        help="Time series bucket size (shows time-based view)",
    )

    parser.add_argument(
        "--tui",
        action="store_true",
        help="Launch interactive TUI",
    )

    parser.add_argument(
        "--no-tui",
        action="store_true",
        help="Disable TUI, use CLI output (default)",
    )

    parser.add_argument(
        "--follow",
        action="store_true",
        help="Follow file for new entries (not yet implemented)",
    )

    args = parser.parse_args()

    # Parse filters
    from_time = None
    to_time = None
    if args.from_time:
        try:
            from_time = datetime.fromisoformat(
                args.from_time.replace("Z", "+00:00")
            )
        except ValueError:
            print(f"Invalid --from time: {args.from_time}", file=sys.stderr)
            sys.exit(1)

    if args.to_time:
        try:
            to_time = datetime.fromisoformat(args.to_time.replace("Z", "+00:00"))
        except ValueError:
            print(f"Invalid --to time: {args.to_time}", file=sys.stderr)
            sys.exit(1)

    # Open file (stdin or file)
    if args.file == "-":
        file_handle = sys.stdin
    else:
        try:
            file_handle = open(args.file, "r")
        except IOError as e:
            print(f"Error opening file: {e}", file=sys.stderr)
            sys.exit(1)

    # Parse log
    print("Parsing log file...", file=sys.stderr)
    agg = Aggregator()
    record_count = 0
    try:
        for record in parse_file(file_handle):
            agg.add_record(record)
            record_count += 1
            if record_count % 10000 == 0:
                print(f"  {record_count} records...", file=sys.stderr)
    finally:
        if args.file != "-":
            file_handle.close()

    print(f"Total: {record_count} records", file=sys.stderr)

    # Apply filters
    if any(
        (
            from_time,
            to_time,
            args.ns_filter,
            args.ip_filter,
            args.app_filter,
            args.op_filter,
            args.min_duration,
        )
    ):
        print("Applying filters...", file=sys.stderr)
        filtered = agg.filter_records(
            from_time=from_time,
            to_time=to_time,
            ns_filter=args.ns_filter,
            ip_filter=args.ip_filter,
            app_filter=args.app_filter,
            op_filter=args.op_filter,
            min_duration=args.min_duration,
        )
        agg.records = filtered
        print(f"After filters: {len(filtered)} records", file=sys.stderr)

    # Set time bucket if needed
    if args.time_bucket:
        agg.set_time_bucket(args.time_bucket)

    # Compute aggregations
    print("Computing aggregations...", file=sys.stderr)
    agg.compute()

    # Display results
    if args.tui and not args.no_tui:
        print("Launching TUI...", file=sys.stderr)
        from mqa.tui import AnalyzerApp
        app = AnalyzerApp(agg)
        app.run()
    else:
        formatter = DisplayFormatter()

        if args.time_bucket:
            formatter.display_time_stats(agg.get_time_stats())
        elif args.group == "shape":
            formatter.display_shape_stats(
                agg.get_shape_stats(),
                limit=args.limit,
                sort_by=args.sort,
                sort_desc=not args.sort_asc,
            )
        elif args.group == "ip":
            formatter.display_ip_stats(
                agg.get_ip_stats(),
                limit=args.limit,
                sort_by=args.sort,
                sort_desc=not args.sort_asc,
            )
        elif args.group == "ns":
            formatter.display_ns_stats(
                agg.get_ns_stats(),
                limit=args.limit,
                sort_by=args.sort,
                sort_desc=not args.sort_asc,
            )

        formatter.display_summary(len(agg.records))


if __name__ == "__main__":
    main()
