"""Storage for query examples per shape, with readahead optimization in mind."""

from typing import Optional
from .models import QueryRecord


class ShapeQueryStore:
    """Stores up to MAX_EXAMPLES QueryRecords per shape key.

    Designed for future extension with readahead/lazy loading strategies.
    Shape key = (namespace, queryHash) tuple.
    """
    MAX_EXAMPLES = 10

    def __init__(self):
        self._store: dict[tuple, list[QueryRecord]] = {}

    def add(self, key: tuple, record: QueryRecord) -> None:
        """Add record to shape if limit not reached."""
        if key not in self._store:
            self._store[key] = []
        if len(self._store[key]) < self.MAX_EXAMPLES:
            self._store[key].append(record)

    def get(self, key: tuple) -> list[QueryRecord]:
        """Get all records for shape (empty list if not found)."""
        return self._store.get(key, [])

    def first(self, key: tuple) -> Optional[QueryRecord]:
        """Get first record for shape, or None."""
        lst = self._store.get(key, [])
        return lst[0] if lst else None

    def count(self, key: tuple) -> int:
        """Count records stored for shape."""
        return len(self._store.get(key, []))

    def clear(self) -> None:
        """Clear all stored records."""
        self._store.clear()
