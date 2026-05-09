# MongoDB Slow Query Analyzer

Tool for analyzing MongoDB slow query logs in Linux terminal. Groups queries by type, IP address, namespace. Computes statistics: count, average, p50, p90, min/max duration and other metrics.

[README.md українською](README.uk.md)
## Installation

```bash
pip install -r requirements.txt
```

Requirements: Python 3.10+ and textual, rich libraries for TUI and tables.

## Quick Start

```bash
# CLI mode (Rich tables)
python3 analyze.py mongodb.log

# TUI mode (interactive)
python3 analyze.py mongodb.log --tui

# Group by IP
python3 analyze.py mongodb.log --group ip --limit 10

# Time slices (by hours, default by minutes)
python3 analyze.py mongodb.log --time-bucket hour

# With filtering
python3 analyze.py mongodb.log --ns dbname --group shape

# Pipe with jq
jq -c 'select(.attr.durationMillis > 1000)' mongodb.log | python3 analyze.py -
```

## CLI Arguments

### Required

- `FILE` — path to log file (or `-` for stdin)

### Grouping and Sorting

| Argument | Values | Description |
|----------|--------|-------------|
| `--group` | shape (default), ip, ns, app | Data slice |
| `--sort` | count (default), p50, p90, max, avg | Sorting |
| `--sort-asc` | - | Ascending (default descending) |
| `--limit` | number (default 20) | Top N rows |

### Filtering

| Argument | Values | Description |
|----------|--------|-------------|
| `--ns` | string | Namespace filter (substring) |
| `--ip` | IP address | Filter by IP (exact match) |
| `--app` | string | Filter appName (substring) |
| `--op` | operation | Filter by command type (find, aggregate, update...) |
| `--from` | ISO date | From time (2026-05-09T00:00:00) |
| `--to` | ISO date | To time |
| `--min-duration` | ms | Minimum duration |

### Time Series

| Argument | Values | Description |
|----------|--------|-------------|
| `--time-bucket` | minute, hour, day | Time grouping |

### Interface

| Argument | Description |
|----------|-------------|
| `--tui` | Run interactive TUI |
| `--no-tui` | Use CLI only (tables) |

## Screenshots

Query type (Shape): (tab 1)

![image](screenshots/screen1.png)


Collection (Namespace.CollectionName):

![image](screenshots/screen2.png)


By IP address:

![image](screenshots/screen3.png)


By Timing buckets:

![image](screenshots/screen4.png)

## Examples

Example line from Slow Query log:
```
{"t":{"$date":"2026-05-09T10:56:07.828+03:00"},"s":"I",  "c":"COMMAND",  "id":51803,   "ctx":"conn68082","msg":"Slow query","attr":{"type":"command","ns":"dbname.CollectionName","appName":"ApplicationName","command":{"aggregate":"CollectionName","pipeline":[{"$project":{"IsActive":1,"subcategories":{"$objectToArray":"$ItemsBySubcategory"}}},{"$unwind":"$subcategories"},{"$match":{"subcategories.v":"3528142","IsActive":true}},{"$group":{"_id":null,"accessoryFilterIds":{"$addToSet":"$_id"}}},{"$lookup":{"from":"MainItemFilters","let":{"accessoryFilterIds":"$accessoryFilterIds"},"pipeline":[{"$match":{"$expr":{"$and":[{"$anyElementTrue":{"$map":{"input":"$$accessoryFilterIds","as":"filterId","in":{"$in":["$$filterId","$AccessoryFilterIds"]}}}},{"$eq":["$IsActive",true]}]}}}],"as":"mainFilters"}},{"$unwind":"$mainFilters"},{"$replaceRoot":{"newRoot":"$mainFilters"}},{"$unwind":"$ItemIds"},{"$group":{"_id":null,"uniqueItemIds":{"$addToSet":"$ItemIds"}}},{"$lookup":{"from":"Items","localField":"uniqueItemIds","foreignField":"_id","as":"items"}},{"$unwind":"$items"},{"$project":{"uniqueItemId":"$items._id","SubcategoryId":"$items.SubcategoryId"}},{"$group":{"_id":"$SubcategoryId","ItemIds":{"$addToSet":"$uniqueItemId"}}},{"$project":{"SubcategoryId":"$_id","ItemIds":1,"_id":0}}],"cursor":{},"$db":"dbname","lsid":{"id":{"$uuid":"abcdef00-1122-3344-5566-0123456789ab"}},"$clusterTime":{"clusterTime":{"$timestamp":{"t":1778313367,"i":2}},"signature":{"hash":{"$binary":{"base64":"ylslCpxdie7cyiglHNVd2cSNKc8=","subType":"0"}},"keyId":7604165921699004418}}},"planSummary":"IXSCAN { IsActive: 1 }","planningTimeMicros":116,"keysExamined":2791191,"docsExamined":12942,"cursorExhausted":true,"numYields":2791,"nreturned":9,"queryHash":"EABDCEBF","planCacheKey":"6B72B91E","queryFramework":"classic","reslen":31023,"locks":{"FeatureCompatibilityVersion":{"acquireCount":{"r":2800}},"Global":{"acquireCount":{"r":2800}},"Mutex":{"acquireCount":{"r":9}}},"readConcern":{"level":"local","provenance":"implicitDefault"},"writeConcern":{"w":1,"wtimeout":0,"provenance":"customDefault"},"storage":{},"remote":"172.16.0.249:51856","protocol":"op_msg","durationMillis":776}}
```

Available metrics:
- `durationMillis` — query duration (ms)
- `keysExamined` — index keys examined
- `docsExamined` — documents examined
- `numYields` — times yielded from lock
- `nreturned` — documents returned (on reads)
- `reslen` — response size (bytes)

### By Query Shapes (default)

```bash
python3 analyze.py mongodb.log --limit 10
```

Shows top 10 query shapes with metrics: count, p50/p90/max duration, total examined documents.

### By IP Addresses

```bash
python3 analyze.py mongodb.log --group ip --sort max --limit 5
```

Find IPs with longest query durations.

### By Namespace + Time Slice

```bash
python3 analyze.py mongodb.log --ns assortment --time-bucket hour
```

Show slow query dynamics from assortment database by hours.

### Filter: Long Queries to Single DB

```bash
python3 analyze.py mongodb.log --app dbnameScheduler --min-duration 500 --group shape --limit 15
```

Top queries from dbnameScheduler longer than 500 ms.

### Pipe from jq

```bash
# Only remove/update operations
jq -c 'select(.attr.type == "remove" or .attr.type == "update")' mongodb.log | python3 analyze.py - --group ns

# Only aggregation on MainItemFilters
jq -c 'select(.attr.ns == "dbname.MainItemFilters" and (.attr.command | keys[0] == "aggregate"))' mongodb.log | python3 analyze.py -

# Queries longer than 1 second
jq -c 'select(.attr.durationMillis > 1000)' mongodb.log | python3 analyze.py - --group shape --limit 20
```

## TUI Mode

Start:
```bash
python3 analyze.py mongodb.log --tui
```

### Main Hotkeys:
- `1` — Query Type (Shape) view
- `2` — Collection (Namespace) view
- `3` — IP view
- `4` — Time view
- `q` — Exit

### Detail View (Shape rows only):
Press `Enter` on any row in Shape view to open query detail modal:

```
┌── Shape Detail ─────────────────────────────────┐
│ Namespace: db.Col   Op: aggregate   Hash: 7ECA  3/7   │
│ Plan: IXSCAN { IsActive: 1 }   App: MyApp      │
│─────────────────────────────────────────────────│
│ {                                                │
│   "aggregate": "CollectionName",                 │
│   "pipeline": [ ... ]                            │
│ }                                                │
│─────────────────────────────────────────────────│
│ [c] Copy  [p] Copy plan+query  [←/→] Nav  [Esc] │
└─────────────────────────────────────────────────┘
```

**Detail View Hotkeys:**
- `←` / `→` — Navigate between stored query examples (up to 10 per shape)
- `c` — Copy current query JSON to clipboard
- `p` — Copy plan + query object to clipboard
- `Esc` / `q` — Close detail view

**Note:** Query detail shows up to 10 real query examples per shape. Each shape groups queries with same namespace + structure (queryHash). Query values differ, but structure is identical (e.g., different `$in` lists or filter values for same query pattern).

## Metrics

For each group, the following are computed:

| Metric | Description |
|--------|-------------|
| Count | Number of queries |
| p0 (min) | Minimum duration |
| p50 (median) | 50th percentile of duration |
| p90 | 90th percentile of duration |
| p100 (max) | Maximum duration |
| Sum | Sum of values (for docs/keys) |
| Avg | Average value |

Metrics:
- `durationMillis` — query duration (ms)
- `keysExamined` — index keys examined
- `docsExamined` — documents examined
- `numYields` — times yielded from lock
- `nreturned` — documents returned (on reads)
- `reslen` — response size (bytes)

## Architecture

```
mqa/
  __init__.py     — Package init
  models.py       — QueryRecord, Stats dataclasses
  parser.py       — NDJSON parser
  aggregator.py   — Grouping + statistics
  display.py      — Rich table rendering
  tui.py          — Textual TUI app
analyze.py        — Entry point
requirements.txt  — Dependencies
```

## Performance

- Parsing 280MB log (~38k queries): ~3.2 sec
- Memory: ~300-500MB (metric lists stored for percentiles)
- Recommend piping through `jq` for large filtering

## Notes

- Slow query logs are NDJSON (one JSON per line)
- Query shape = `(namespace, queryHash)` — identifies query type
- WRITE-layer entries (update/remove) duplicated from COMMAND layer — automatically skipped
- `queryHash` absent on getMore, insert, commitTransaction — grouped separately
- Stdin: by default unfiltered data is piped, filtering can be done with jq or CLI arguments
