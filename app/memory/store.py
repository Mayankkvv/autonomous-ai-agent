# app/memory/store.py

import json
import os
import tempfile
import threading                       # For thread-safe file writes
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone
from pathlib import Path               # Modern, clean file path handling
from loguru import logger


class JSONStore:
    """
    A simple, file-based key-value store using JSON.

    WHY JSON files first?
    - Zero setup — no database to install
    - Human-readable — you can open and inspect memory files
    - Easy to reset — just delete the file
    - Good enough for development and small deployments

    HOW it works:
    - Each "collection" is one JSON file (e.g., conversations.json)
    - Records are stored as a dict: {id: record_data}
    - Thread-safe: uses a lock so concurrent requests don't corrupt data

    SWAPPING TO MongoDB LATER:
    - Replace this class with a MongoStore class
    - Keep the same method signatures (save, get, find, delete, list)
    - All memory managers continue working without changes ✅
    """

    # Base directory where all memory files are stored
    BASE_DIR = Path("data/memory")

    # One lock per file — prevents race conditions
    _locks: Dict[str, threading.Lock] = {}

    def __init__(self, collection: str):
        self.collection = collection
        self.file_path  = self.BASE_DIR / f"{collection}.json"

        self.BASE_DIR.mkdir(parents=True, exist_ok=True)
        self._lock = self._locks.setdefault(collection, threading.RLock())

    def transaction(self):
        """Serialize a read-modify-write sequence within the app process."""
        return self._lock

    # ─────────────────────────────────────────────────────
    # Core CRUD Operations
    # ─────────────────────────────────────────────────────

    def save(self, record_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Save or update a record.

        Args:
            record_id: Unique identifier for this record
            data: The data to store

        Returns:
            The saved record (with added metadata)
        """
        with self._lock:                          # Thread-safe write
            store = self._read()

            # Add metadata automatically
            now = datetime.now(timezone.utc).isoformat()
            data["_created_at"] = store.get(record_id, {}).get("_created_at", now)
            data["_updated_at"] = now             # Always update
            data["_id"] = record_id

            store[record_id] = data
            self._write(store)

        logger.debug(f"💾 Saved [{self.collection}] id={record_id}")
        return data

    def get(self, record_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a record by ID.

        Returns:
            The record dict, or None if not found
        """
        store = self._read()
        record = store.get(record_id)
        if record:
            logger.debug(f"📖 Retrieved [{self.collection}] id={record_id}")
        return record

    def find(
        self,
        filters: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = 50,
        sort_by: str = "_updated_at",
        descending: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Find records matching optional filters.

        Args:
            filters: Dict of field:value pairs to match
                     e.g., {"session_id": "abc123"}
            limit: Max records to return
            sort_by: Field to sort by
            descending: Newest first if True

        Returns:
            List of matching records
        """
        store = self._read()
        records = list(store.values())

        # Apply filters
        if filters:
            for key, value in filters.items():
                records = [r for r in records if r.get(key) == value]

        # Sort
        records.sort(
            key=lambda r: r.get(sort_by, ""),
            reverse=descending,
        )

        return records[:limit]

    def delete(self, record_id: str) -> bool:
        """
        Delete a record by ID.

        Returns:
            True if deleted, False if not found
        """
        with self._lock:
            store = self._read()
            if record_id not in store:
                return False
            del store[record_id]
            self._write(store)

        logger.debug(f"🗑️  Deleted [{self.collection}] id={record_id}")
        return True

    def list_ids(self) -> List[str]:
        """Return all record IDs in this store."""
        return list(self._read().keys())

    def count(self, filters: Optional[Dict] = None) -> int:
        """Count records, optionally filtered."""
        return len(self.find(filters=filters, limit=99999))

    def clear_all(self) -> int:
        """
        Delete ALL records. Use carefully!
        Returns the number of records deleted.
        """
        with self._lock:
            store = self._read()
            count = len(store)
            self._write({})
        logger.warning(f"⚠️  Cleared all [{self.collection}] ({count} records)")
        return count

    # ─────────────────────────────────────────────────────
    # Private File I/O
    # ─────────────────────────────────────────────────────

    def _read(self) -> Dict:
        """Never overwrite an unreadable or corrupt store with an empty one."""
        with self._lock:
            try:
                with self.file_path.open(encoding="utf-8") as stream:
                    return json.load(stream)
            except FileNotFoundError:
                return {}

    def _write(self, data: Dict):
        """Replace only after the entire file has been successfully written."""
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=self.BASE_DIR, delete=False
        ) as stream:
            path = Path(stream.name)
            try:
                json.dump(data, stream, ensure_ascii=False, default=str)
                stream.flush()
                os.fsync(stream.fileno())
            except Exception:
                stream.close()
                path.unlink(missing_ok=True)
                raise
        try:
            os.replace(path, self.file_path)
        finally:
            path.unlink(missing_ok=True)
