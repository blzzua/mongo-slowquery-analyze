# MongoDB Slow Query Analyzer — Claude.md

## Project Overview

MongoDB slow query log analyzer: CLI + TUI for grouping, filtering, and exploring slow queries.
Full docs: [README.md](README.md) | [PLAN.md](PLAN.md)

## High-Level Concepts

### Shape (Query Type)
- **Definition**: Tuple of `(namespace, queryHash)`
- **What it groups**: Queries with identical structure (operators, field names, pipeline stages)
- **What differs**: Parameter values (e.g., `{_id: 1}` vs `{_id: 999}`, different `$in` lists)
- **UI Label**: "Query Type" (tab 1 in TUI)
- **Storage**: One "first" example + up to 10 real query records (ShapeQueryStore)
- **Identifies**: Query pattern and index usage plan

### QueryRecord
- **Source**: One NDJSON log entry (MongoDB slow query log)
- **Contains**: timestamp, op_type (command/update/remove), command_op (find/aggregate/etc),
  namespace (db.collection), metrics (duration, keysExamined, docsExamined, etc),
  raw_command (full JSON), plan_summary (IXSCAN/COLLSCAN)
- **File**: `mqa/models.py`

### Stats
- **Purpose**: Aggregated statistics for a group (shape/IP/namespace/time bucket)
- **Metrics**: Count, p50/p90/max/min/avg for duration/keys/docs/yields/returned/reslen
- **Storage**: `MetricStats` list (for percentile calculation)
- **Empty buckets**: Represented with sentinel values (None → displays as "–" in tables)

### Time Bucket
- **Purpose**: Group queries by time interval
- **Modes**: minute (default), hour, day
- **Future**: m/h/d hotkeys in TUI to switch on-the-fly
- **Zero-fill**: Missing buckets between events filled with count=0 (protected by time-unit boundary)

## Architecture

```
mqa/
  models.py         → QueryRecord, Stats, MetricStats dataclasses
  parser.py         → NDJSON → QueryRecord conversion
  aggregator.py     → grouping, statistics, time buckets
  shape_store.py    → per-shape query storage (up to 10 examples)
  display.py        → Rich tables (CLI mode)
  tui.py            → Textual TUI app, modals, navigation
analyze.py          → entry point (CLI args, mode selection)
```

## Key Files & Patterns

### Parser: `mqa/parser.py`
- Extracts: timestamp, op_type, command_op, ns, metrics, raw_command, plan_summary
- Handles: COMMAND layer, WRITE layer (update/remove), getMore
- Special: originatingCommand for getMore (real query, not just getMore marker)

### Aggregator: `mqa/aggregator.py`
- `compute()`: resets all groups, iterates records, populates by_shape/by_ip/by_ns/by_time
- `shape_store: ShapeQueryStore`: stores up to 10 queries per shape key
- Future: metadata dict in Stats for representative command_op + plan_summary per group

### ShapeQueryStore: `mqa/shape_store.py`
- Simple: `dict[shape_key] → list[QueryRecord]` (max 10 per shape)
- Methods: `add()`, `get()`, `first()`, `count()`, `clear()`
- Design: public API stable for future readahead/lazy-load extension

### TUI: `mqa/tui.py`
- `AnalyzerApp`: main Textual app wrapper
- `StatsTable`: DataTable-based, sortable, 4 view types (shape/ns/ip/time)
- `QueryDetailModal`: scrollable JSON + navigation (← →) + copy ([c]/[p])
- Hotkeys: 1/2/3/4 (tabs), ← → (query nav), c/p (copy), Esc/q (close)

## Terminology Map

| Concept | UI Label | Internal | File |
|---------|----------|----------|------|
| Shape (query pattern) | "Query Type" | (ns, queryHash) tuple | aggregator.py |
| Namespace | "Collection" | db.collection string | aggregator.py |
| IP address | "IP" | remote_ip string | models.py |
| Time interval | "Time" | datetime (bucketed) | aggregator.py |
| Query example list | Detail Modal | list[QueryRecord] | shape_store.py |

## Development Notes

### Adding a new view
1. Add method to Aggregator: `get_xxx_stats() → Dict[key, Stats]`
2. Add column in StatsTable: `_populate_xxx()` method
3. Add tab: add binding in AnalyzerApp + `action_view_xxx()`

### Extending metrics
1. QueryRecord: add field (e.g., `new_metric: int`)
2. Parser: extract from attr dict
3. Aggregator: `add_metric_value("new_metric", ...)`
4. Display: add column to StatsTable, update format string

### Clipboard fallback chain
- Try: xclip → xsel → wl-copy
- Fallback: write to `/tmp/mqa_query.json` (function: `_copy_to_clipboard()`)

## Testing

See [PLAN.md](PLAN.md) Testing Checklist section.

Key scenarios:
- Parse 280MB+ log without memory spike
- Navigate 10 queries per shape (arrow keys work)
- Time bucket mode: minute → zero-fill within hour, not across days
- Empty buckets: display "–" for metrics, count=0 only

## Future Readahead Strategy

ShapeQueryStore designed for future extension:
- Current: store all examples in memory (10 per shape)
- Future: file index + lazy-load on query nav
- Public API: `.get(shape_key) → list[QueryRecord]` — no caller change needed
- Implementation: add `prefetch()`, `get_range()` methods internally
