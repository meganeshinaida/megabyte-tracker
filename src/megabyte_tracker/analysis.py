# SPDX-License-Identifier: GPL-3.0-or-later
"""Questions about the stored usage. Ranges are half-open [start, end) in UTC seconds.

Grouping by hour/day/month happens in Python with local time, so results
match the clock on the wall where the user lives.
"""

import sqlite3
import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from megabyte_tracker.phone.packages import label_for_uid

HOTSPOT_UID = -5
SPIKE_FACTOR = 3
SPIKE_MIN_BYTES = 500 * 2**20


@dataclass(frozen=True)
class AppUsage:
    label: str
    uid: int
    total: int
    background: int


def _rows(conn: sqlite3.Connection, start: int, end: int, network: str | None):
    sql = "SELECT start, network, SUM(rx + tx) FROM usage WHERE start >= ? AND start < ?"
    params: list = [start, end]
    if network:
        sql += " AND network = ?"
        params.append(network)
    sql += " GROUP BY start, network"
    return conn.execute(sql, params).fetchall()


def top_apps(
    conn: sqlite3.Connection, network: str | None, start: int, end: int, limit: int = 15
) -> list[AppUsage]:
    sql = """
        SELECT u.uid, n.label, SUM(u.rx + u.tx),
               SUM(CASE WHEN u.state = 'background' THEN u.rx + u.tx ELSE 0 END)
        FROM usage u
        LEFT JOIN app_names n ON n.device_id = u.device_id AND n.uid = u.uid
        WHERE u.start >= ? AND u.start < ?"""
    params: list = [start, end]
    if network:
        sql += " AND u.network = ?"
        params.append(network)
    sql += " GROUP BY u.device_id, u.uid"

    merged: dict[str, list[int]] = {}
    for uid, label, total, background in conn.execute(sql, params):
        name = label or label_for_uid(uid, {})
        acc = merged.setdefault(name, [uid, 0, 0])
        acc[1] += total
        acc[2] += background
    apps = [AppUsage(name, uid, total, bg) for name, (uid, total, bg) in merged.items()]
    apps.sort(key=lambda a: (-a.total, a.label))
    return apps[:limit]


def totals(conn: sqlite3.Connection, start: int, end: int) -> dict[str, int]:
    result = {"mobile": 0, "wifi": 0, "hotspot": 0}
    for network, total in conn.execute(
        "SELECT network, SUM(rx + tx) FROM usage WHERE start >= ? AND start < ? GROUP BY network",
        (start, end),
    ):
        result[network] = total
    (hotspot,) = conn.execute(
        "SELECT COALESCE(SUM(rx + tx), 0) FROM usage "
        "WHERE uid = ? AND network = 'mobile' AND start >= ? AND start < ?",
        (HOTSPOT_UID, start, end),
    ).fetchone()
    result["hotspot"] = hotspot
    return result


def by_month(conn: sqlite3.Connection, start: int, end: int) -> list[tuple[str, str, int]]:
    acc: dict[tuple[str, str], int] = defaultdict(int)
    for ts, network, total in _rows(conn, start, end, None):
        acc[(datetime.fromtimestamp(ts).strftime("%Y-%m"), network)] += total
    return [(month, network, total) for (month, network), total in sorted(acc.items())]


def by_hour(conn: sqlite3.Connection, start: int, end: int, network: str = "mobile") -> list[int]:
    hours = [0] * 24
    for ts, _, total in _rows(conn, start, end, network):
        hours[datetime.fromtimestamp(ts).hour] += total
    return hours


def _by_day(conn, start, end, network) -> dict[str, int]:
    days: dict[str, int] = defaultdict(int)
    for ts, _, total in _rows(conn, start, end, network):
        days[datetime.fromtimestamp(ts).strftime("%Y-%m-%d")] += total
    return days


def top_days(
    conn: sqlite3.Connection, start: int, end: int, network: str = "mobile", limit: int = 10
) -> list[tuple[str, int]]:
    days = _by_day(conn, start, end, network)
    return sorted(days.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]


def spikes(
    conn: sqlite3.Connection, start: int, end: int, network: str = "mobile"
) -> list[tuple[str, int]]:
    days = _by_day(conn, start, end, network)
    if not days:
        return []
    median = statistics.median(days.values())
    threshold = max(median * SPIKE_FACTOR, SPIKE_MIN_BYTES)
    return sorted(((d, v) for d, v in days.items() if v > threshold), key=lambda kv: -kv[1])


def measured_range(conn: sqlite3.Connection) -> tuple[int, int] | None:
    first, last = conn.execute(
        "SELECT MIN(start), MAX(start) FROM usage WHERE kind = 'measured'"
    ).fetchone()
    return None if first is None else (first, last)
