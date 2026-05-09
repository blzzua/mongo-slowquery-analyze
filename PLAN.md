# MongoDB Slow Query Analyzer — Development Plan

## Completed

### Phase 1: Basic Analysis (✓)
- [x] NDJSON parser with QueryRecord extraction
- [x] Aggregator: grouping by shape, IP, namespace, app, time
- [x] Rich CLI tables with sorting
- [x] Textual TUI with 4 views (shape/ns/ip/time)

### Phase 2: Detail View (✓)
- [x] QueryDetailModal with full query JSON + plan
- [x] Clipboard copy: [c] query, [p] plan+query (xclip/xsel/wl-copy + fallback)
- [x] Query navigation: ← → arrows, N/M counter in header
- [x] Store up to 10 queries per shape (ShapeQueryStore)

## In Progress

None.

## TODO

### High Priority

#### 1. Time series: fill zero buckets between events
- [ ] Problem: time buckets with no events are skipped; gaps in view
- [ ] Solution: generate missing buckets with count=0 between first & last event
- [ ] Protection: fill zeros only within adjacent time units
  - For minute buckets: fill gaps within same hour (00:00-00:59 → all 60 minutes)
  - For hour buckets: fill gaps within same day (00:00-23:59 → all 24 hours)
  - For day buckets: fill gaps within same month or year window
- [ ] Empty bucket metrics: use sentinel value (e.g., None) that displays as "–" in table
  - count=0 (valid), p50/p90/max/min="–", avg="–"
- [ ] Update Aggregator.get_time_stats() → insert empty Stats for missing buckets
- [ ] Update tui.py: handle "–" display for empty buckets (no crash on percentile calc)
- [ ] Test: log with events at 00:01, 00:03 (minute bucket) → show 3 rows (n, 0, k)

#### 2. Shape view: add Op + Plan columns
- [ ] Aggregator: store representative command_op + plan_summary in Stats
- [ ] Stats: add metadata dict for non-metric values (one op/plan per shape)
- [ ] TUI shape table: add "Op" + "Plan" columns
- [ ] Requires Stats refactor: metrics dict + metadata dict

#### 3. Filter panel in TUI
- [ ] Press `f` key → show input panel
- [ ] Accept filter: ns/ip/app/op/min-duration
- [ ] Re-compute aggregations on apply
- [ ] Show active filters in title bar

#### 4. Time bucket selector in Time view
- [ ] Add hotkeys in time view: `m` (minute), `h` (hour), `d` (day)
- [ ] Show current bucket in title: "Time (minute)" or "Time (hour)"
- [ ] On key press: change time_bucket_seconds, re-compute, refresh table
- [ ] Persist bucket choice for session (not persistent across runs)
- [ ] Default: minute (current behavior)

#### 5. Keyboard shortcuts docs
- [ ] Add help screen: press `?` or `h` → show keybindings
- [ ] List all hotkeys: 1/2/3/4 (tabs), f (filter), c/p (copy), ← → (nav), m/h/d (time bucket), q (quit)

### Medium Priority

#### 6. Clipboard copy on current query (not first)
- [ ] Update action_copy_query / action_copy_plan_query
- [ ] Use self._queries[self._idx] (currently always uses index 0)
- [ ] Test: navigate to query #3, [c] → should copy query #3

#### 7. CLI: --output json
- [ ] Add --output flag: json | table | tui
- [ ] JSON: array of shape groups with all stats
- [ ] Machine-readable for piping to jq / other tools

#### 8. Performance: profile memory usage
- [ ] Test on 280MB+ log files
- [ ] Measure peak memory with 38k+ queries
- [ ] Consider: lazy-load queries from file instead of storing in memory

#### 9. Readahead optimization in ShapeQueryStore
- [ ] Implement prefetch(key) → load next batch from file
- [ ] get_range(key, start, end) → return slice with minimal I/O
- [ ] Design file index: (shape_key) → [(line_offset, length), ...]

### Low Priority

#### 10. Follow mode: --follow
- [ ] Tail new MongoDB slow query entries
- [ ] Update aggregations in real-time
- [ ] Show notification on new slow query

#### 11. Export: --export-queries <shape_key>
- [ ] Dump all (or top N) queries for a shape to NDJSON
- [ ] Useful for offline analysis / benchmarking

#### 12. Time series visualization
- [ ] --chart (ascii bar chart of query count by time bucket)
- [ ] Show trend (↑ / ↓) for p50/p90 duration

## Known Limitations

- ShapeQueryStore stores max 10 queries per shape → may miss rare patterns
  (Future readahead will page on-demand without storing all in memory)
- Clipboard fallback to /tmp/mqa_query.json (not ideal on shared systems)
- TUI: no save/export from modal (copy to clipboard only)
- Filter: no persistence across TUI session

## Architecture Notes

### Parser (mqa/parser.py)
- Input: NDJSON slow query logs (one JSON per line)
- Output: list[QueryRecord] with all metrics + raw_command dict
- Handles: command layer, write layer (update/remove), getMore

### Aggregator (mqa/aggregator.py)
- compute(): groups records, calculates stats
- Uses ShapeQueryStore for query examples (up to 10 per shape)
- Stats: MetricStats (percentiles) + future metadata dict

### ShapeQueryStore (mqa/shape_store.py)
- Simple in-memory store: dict[shape_key] → list[QueryRecord]
- Future: add lazy-loading, prefetch, file indexing
- No changes to public API when adding readahead

### TUI (mqa/tui.py)
- StatsTable: DataTable-based, sortable columns
- QueryDetailModal: scrollable JSON + nav + copy
- AnalyzerApp: routes between 4 views

### Display (mqa/display.py)
- Rich tables for CLI mode
- Minimal, no TUI logic

## Testing Checklist

- [ ] Parse 280MB+ log without memory spike
- [ ] Navigate 10 queries per shape (all arrows work)
- [ ] Copy [c] query #5 → should get query #5 JSON (not #1)
- [ ] Filter ns → re-compute stats, check totals
- [ ] Sort columns (numeric only, text ignored)
- [ ] Exit TUI cleanly (q, Esc)
