"""Non-destructive provenance sidecar for memory observations.

This module deliberately does not read, rewrite, migrate, or delete existing
memory files or databases. Callers must supply a stable memory reference and
metadata explicitly. The sidecar stores metadata only, never memory content.

It is not wired into Dream or retrieval yet; that is intentional. The first
integration stage can run in shadow/observation mode and be disabled by simply
not calling this module.
"""
from __future__ import annotations

import hashlib
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Literal

Attribution = Literal["said", "inferred", "external", "unknown"]
Status = Literal["candidate", "reviewed", "rejected", "accepted"]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    memory_ref TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    source_ref TEXT NOT NULL DEFAULT '',
    attribution TEXT NOT NULL CHECK (
        attribution IN ('said', 'inferred', 'external', 'unknown')
    ),
    confidence REAL CHECK (
        confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)
    ),
    observed_at TEXT NOT NULL,
    verified_at TEXT,
    content_hash TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'candidate' CHECK (
        status IN ('candidate', 'reviewed', 'rejected', 'accepted')
    )
);
CREATE INDEX IF NOT EXISTS observations_memory_ref_idx
    ON observations(memory_ref, id DESC);
"""


def sidecar_path(workspace: Path) -> Path:
    """Return the isolated sidecar path; does not create any files."""
    return Path(workspace) / "memory" / ".memory_intelligence.sqlite3"


def fingerprint(text: str) -> str:
    """Return a one-way digest for matching a memory version without storing it."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=5.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.executescript(_SCHEMA)
    return connection


@contextmanager
def _database(path: Path) -> Iterator[sqlite3.Connection]:
    db = _connect(path)
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def append_observation(
    workspace: Path,
    *,
    memory_ref: str,
    source_kind: str,
    attribution: Attribution = "unknown",
    source_ref: str = "",
    confidence: float | None = None,
    content_hash: str = "",
    status: Status = "candidate",
    observed_at: str | None = None,
    verified_at: str | None = None,
) -> int:
    """Append metadata for one memory item; never stores the item's text.

    Observations are append-only so a later assessment cannot erase the
    provenance history. Existing memory stores remain untouched.
    """
    if not memory_ref.strip():
        raise ValueError("memory_ref must not be empty")
    if not source_kind.strip():
        raise ValueError("source_kind must not be empty")
    if attribution not in {"said", "inferred", "external", "unknown"}:
        raise ValueError("invalid attribution")
    if status not in {"candidate", "reviewed", "rejected", "accepted"}:
        raise ValueError("invalid status")
    if confidence is not None and not 0.0 <= confidence <= 1.0:
        raise ValueError("confidence must be between 0 and 1")
    timestamp = observed_at or datetime.now(timezone.utc).isoformat()
    path = sidecar_path(workspace)
    with _database(path) as db:
        cursor = db.execute(
            """INSERT INTO observations
               (memory_ref, source_kind, source_ref, attribution, confidence,
                observed_at, verified_at, content_hash, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (memory_ref, source_kind, source_ref, attribution, confidence,
             timestamp, verified_at, content_hash, status),
        )
        return int(cursor.lastrowid)


def observations_for(workspace: Path, memory_ref: str) -> list[dict[str, object]]:
    """Read observations for one reference, oldest first; empty if not initialized."""
    path = sidecar_path(workspace)
    if not path.is_file():
        return []
    with _database(path) as db:
        rows = db.execute(
            """SELECT id, memory_ref, source_kind, source_ref, attribution,
                      confidence, observed_at, verified_at, content_hash, status
               FROM observations WHERE memory_ref = ? ORDER BY id ASC""",
            (memory_ref,),
        ).fetchall()
    return [dict(row) for row in rows]
