import json
from datetime import datetime
from typing import Optional, Iterator
from .models import QueryRecord


def parse_line(line: str) -> Optional[QueryRecord]:
    """Parse a single NDJSON line into QueryRecord.

    Skips COMMAND-layer write envelopes (ns ending with .$cmd).
    Returns None if line is invalid or should be skipped.
    """
    try:
        obj = json.loads(line)
    except json.JSONDecodeError:
        return None

    if "attr" not in obj:
        return None

    attr = obj["attr"]

    # Skip COMMAND-layer write envelopes (ns ends with .$cmd)
    ns = attr.get("ns", "")
    if ns.endswith(".$cmd"):
        return None

    # Extract timestamp
    try:
        ts_str = obj.get("t", {}).get("$date", "")
        timestamp = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None

    # Extract operation type and command
    op_type = attr.get("type", "")
    cmd = attr.get("command", {})
    command_op = next(iter(cmd), "unknown") if cmd else "unknown"

    # For getMore — originatingCommand has the real query structure
    if command_op == "getMore":
        raw_command = attr.get("originatingCommand", cmd)
    else:
        raw_command = cmd

    # Extract namespace parts
    parts = ns.split(".", 1)
    db = parts[0] if parts else ""
    collection = parts[1] if len(parts) > 1 else ""

    # Extract IP (strip port)
    remote = attr.get("remote", ":")
    remote_ip = remote.split(":")[0]

    # Extract metrics (handle None/missing)
    duration_ms = attr.get("durationMillis", 0)
    keys_examined = attr.get("keysExamined")
    docs_examined = attr.get("docsExamined")
    num_yields = attr.get("numYields", 0)
    n_returned = attr.get("nreturned")
    reslen = attr.get("reslen")

    return QueryRecord(
        timestamp=timestamp,
        op_type=op_type,
        command_op=command_op,
        ns=ns,
        db=db,
        collection=collection,
        query_hash=attr.get("queryHash"),
        plan_cache_key=attr.get("planCacheKey"),
        app_name=attr.get("appName"),
        remote_ip=remote_ip,
        plan_summary=attr.get("planSummary"),
        raw_command=raw_command,
        duration_ms=duration_ms,
        keys_examined=keys_examined,
        docs_examined=docs_examined,
        num_yields=num_yields,
        n_returned=n_returned,
        reslen=reslen,
    )


def parse_file(file_handle) -> Iterator[QueryRecord]:
    """Streaming parser for log files (or stdin).

    Yields QueryRecord for each valid line.
    """
    for line in file_handle:
        record = parse_line(line)
        if record:
            yield record
