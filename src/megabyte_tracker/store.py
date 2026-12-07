# SPDX-License-Identifier: GPL-3.0-or-later
"""Local SQLite storage. Everything stays on this computer."""

import os
import re
import sqlite3
from pathlib import Path

from megabyte_tracker.models import UsageBucket

SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    device_id TEXT PRIMARY KEY,
    manufacturer TEXT,
    model TEXT,
    android TEXT,
    last_seen INTEGER
);
CREATE TABLE IF NOT EXISTS usage (
    device_id TEXT NOT NULL,
    network TEXT NOT NULL,
    uid INTEGER NOT NULL,
    state TEXT NOT NULL,
    start INTEGER NOT NULL,
    duration INTEGER NOT NULL,
    rx INTEGER NOT NULL,
    tx INTEGER NOT NULL,
    kind TEXT NOT NULL DEFAULT 'measured',
    PRIMARY KEY (device_id, network, uid, state, start)
);
CREATE INDEX IF NOT EXISTS usage_start ON usage (start);
CREATE TABLE IF NOT EXISTS app_names (
    device_id TEXT NOT NULL,
    uid INTEGER NOT NULL,
    label TEXT NOT NULL,
    PRIMARY KEY (device_id, uid)
);
CREATE TABLE IF NOT EXISTS estimates (
    month TEXT PRIMARY KEY,
    mobile_bytes INTEGER NOT NULL,
    kind TEXT NOT NULL DEFAULT 'estimated'
);
"""

_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def default_db_path() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    folder = Path(base) / "megabyte-tracker"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return folder / "usage.sqlite"


def open_db(path: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    return conn


def save_device(conn: sqlite3.Connection, device_id: str, info: dict[str, str], seen_at: int):
    with conn:
        conn.execute(
            """INSERT INTO devices (device_id, manufacturer, model, android, last_seen)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT (device_id) DO UPDATE SET
                 manufacturer = excluded.manufacturer, model = excluded.model,
                 android = excluded.android, last_seen = excluded.last_seen""",
            (device_id, info.get("manufacturer"), info.get("model"), info.get("android"), seen_at),
        )


def save_buckets(conn: sqlite3.Connection, buckets: list[UsageBucket]) -> int:
    """Insert or grow buckets. Returns how many rows were inserted or changed.

    The phone keeps growing its newest bucket, so a re-read value only ever
    replaces a stored one when it is larger; collecting twice never double counts.
    """
    before = conn.total_changes
    with conn:
        conn.executemany(
            """INSERT INTO usage (device_id, network, uid, state, start, duration, rx, tx, kind)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (device_id, network, uid, state, start) DO UPDATE SET
                 rx = MAX(usage.rx, excluded.rx), tx = MAX(usage.tx, excluded.tx)
               WHERE excluded.rx > usage.rx OR excluded.tx > usage.tx""",
            [
                (b.device_id, b.network, b.uid, b.state, b.start, b.duration, b.rx, b.tx, b.kind)
                for b in buckets
            ],
        )
    return conn.total_changes - before


def drop_missing(conn: sqlite3.Connection, device_id: str, buckets: list[UsageBucket]) -> int:
    """Delete stored measured rows inside the dump's time window that the dump no longer has.

    A dump is complete for the window it covers. When an app is uninstalled,
    Android moves its history to the "removed apps" uid; without this, those
    bytes would be counted twice. Rows older than the dump are kept.
    """
    if not buckets:
        return 0
    first = min(b.start for b in buckets)
    last = max(b.start for b in buckets)
    keep = {(b.network, b.uid, b.state, b.start) for b in buckets}
    stale = [
        row
        for row in conn.execute(
            "SELECT network, uid, state, start FROM usage "
            "WHERE device_id = ? AND kind = 'measured' AND start >= ? AND start <= ?",
            (device_id, first, last),
        )
        if tuple(row) not in keep
    ]
    with conn:
        conn.executemany(
            "DELETE FROM usage WHERE device_id = ? AND network = ? AND uid = ? AND state = ? "
            "AND start = ?",
            [(device_id, *row) for row in stale],
        )
    return len(stale)


def save_app_labels(conn: sqlite3.Connection, device_id: str, labels: dict[int, str]) -> None:
    with conn:
        conn.executemany(
            """INSERT INTO app_names (device_id, uid, label) VALUES (?, ?, ?)
               ON CONFLICT (device_id, uid) DO UPDATE SET label = excluded.label""",
            [(device_id, uid, label) for uid, label in labels.items()],
        )


def save_estimate(conn: sqlite3.Connection, month: str, mobile_bytes: int) -> None:
    if not _MONTH.match(month):
        raise ValueError(f"Month must look like 2026-03, got {month!r}")
    if mobile_bytes < 0:
        raise ValueError("Estimated bytes cannot be negative")
    with conn:
        conn.execute(
            """INSERT INTO estimates (month, mobile_bytes) VALUES (?, ?)
               ON CONFLICT (month) DO UPDATE SET mobile_bytes = excluded.mobile_bytes""",
            (month, mobile_bytes),
        )
