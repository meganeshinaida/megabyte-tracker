# SPDX-License-Identifier: GPL-3.0-or-later
"""Everyday help: today's usage, your data bundle, and alerts when something is off."""

import sqlite3
import statistics
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from megabyte_tracker import analysis, laptop

MIB = 2**20
GIB = 2**30
TYPICAL_DAYS = 14
SPIKE_FACTOR = 2
SPIKE_MIN = 300 * MIB
BACKGROUND_MIN = 300 * MIB
HOTSPOT_MIN = 1 * GIB
LAPTOP_METERED_MIN = 500 * 2**20
LOW_BUNDLE_SHARE = 0.1


@dataclass(frozen=True)
class Alert:
    key: str
    title: str
    body: str


def _fmt(n: int) -> str:
    return f"{n / GIB:.1f} GB" if n >= GIB else f"{round(n / MIB)} MB"


def _midnight(d: date) -> int:
    return int(datetime(d.year, d.month, d.day).timestamp())


def _today(now: int) -> date:
    return datetime.fromtimestamp(now).date()


def _mobile(conn: sqlite3.Connection, start: int, end: int) -> int:
    return analysis.totals(conn, start, end)["mobile"]


def typical_day(conn: sqlite3.Connection, now: int) -> int:
    """Median mobile use over the last 14 full days that have data."""
    today = _today(now)
    days = analysis._by_day(
        conn, _midnight(today - timedelta(days=TYPICAL_DAYS)), _midnight(today), "mobile"
    )
    return int(statistics.median(days.values())) if days else 0


# --- bundle -----------------------------------------------------------------


def _ensure_settings(conn: sqlite3.Connection) -> None:
    conn.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")


def set_bundle(conn: sqlite3.Connection, size_gb: float, start: str, days: int) -> None:
    if size_gb <= 0:
        raise ValueError("Bundle size must be more than 0 GB")
    try:
        date.fromisoformat(start)
    except ValueError:
        raise ValueError(f"Start date must look like 2026-12-10, got {start!r}") from None
    if days <= 0:
        raise ValueError("Bundle days must be at least 1")
    _ensure_settings(conn)
    with conn:
        conn.executemany(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
            [("bundle_gb", str(size_gb)), ("bundle_start", start), ("bundle_days", str(days))],
        )


def clear_bundle(conn: sqlite3.Connection) -> None:
    _ensure_settings(conn)
    with conn:
        conn.execute("DELETE FROM settings WHERE key LIKE 'bundle_%'")


def bundle_status(conn: sqlite3.Connection, now: int) -> dict | None:
    _ensure_settings(conn)
    cfg = dict(conn.execute("SELECT key, value FROM settings WHERE key LIKE 'bundle_%'"))
    if len(cfg) < 3:
        return None
    size = int(float(cfg["bundle_gb"]) * GIB)
    start = date.fromisoformat(cfg["bundle_start"])
    end = start + timedelta(days=int(cfg["bundle_days"]))
    start_ts, end_ts = _midnight(start), _midnight(end)

    used = _mobile(conn, start_ts, min(now, end_ts) + 1)
    elapsed_days = max((min(now, end_ts) - start_ts) / 86400, 1 / 24)
    per_day = used / elapsed_days
    runs_out = datetime.fromtimestamp(start_ts + size / per_day * 86400).date() if per_day else None
    return {
        "size": size,
        "used": used,
        "remaining": max(size - used, 0),
        "starts": start.isoformat(),
        "ends": end.isoformat(),
        "days_left": max((end - _today(now)).days, 0),
        "per_day": int(per_day),
        "runs_out": runs_out.isoformat() if runs_out else None,
        "on_track": runs_out is None or runs_out >= end,
    }


# --- today ------------------------------------------------------------------


def today_report(conn: sqlite3.Connection, now: int) -> dict:
    today = _today(now)
    start, end = _midnight(today), _midnight(today + timedelta(days=1))
    t = analysis.totals(conn, start, end)
    apps = analysis.top_apps(conn, "mobile", start, end, limit=5)
    return {
        "date": today.isoformat(),
        "mobile": t["mobile"],
        "wifi": t["wifi"],
        "hotspot": t["hotspot"],
        "typical_day": typical_day(conn, now),
        "top_apps": [
            {"label": a.label, "total": a.total, "background": a.background} for a in apps
        ],
        "bundle": bundle_status(conn, now),
    }


# --- alerts -----------------------------------------------------------------


def check_alerts(conn: sqlite3.Connection, now: int) -> list[Alert]:
    report = today_report(conn, now)
    alerts: list[Alert] = []
    typical = report["typical_day"]
    if typical and report["mobile"] > max(typical * SPIKE_FACTOR, SPIKE_MIN):
        alerts.append(
            Alert(
                "spike",
                "Unusual data use today",
                f"{_fmt(report['mobile'])} so far — a normal day is about {_fmt(typical)}.",
            )
        )
    for app in report["top_apps"]:
        if app["label"] != "Hotspot / tethering" and app["background"] > BACKGROUND_MIN:
            alerts.append(
                Alert(
                    f"background:{app['label']}",
                    "An app is using data in the background",
                    f"{app['label']} used {_fmt(app['background'])} while you weren't using it.",
                )
            )
    if report["hotspot"] > HOTSPOT_MIN:
        alerts.append(
            Alert(
                "hotspot",
                "Your hotspot is sharing a lot",
                f"{_fmt(report['hotspot'])} went to other devices today. Turn it off if idle.",
            )
        )
    on_metered = laptop.metered_today(conn, now)
    if on_metered > LAPTOP_METERED_MIN:
        alerts.append(
            Alert(
                "laptop_metered",
                "Your laptop is using your phone's data",
                f"{_fmt(on_metered)} today on a metered network such as your hotspot.",
            )
        )
    bundle = report["bundle"]
    if bundle and bundle["days_left"] > 0:
        if bundle["remaining"] < bundle["size"] * LOW_BUNDLE_SHARE:
            alerts.append(
                Alert(
                    "bundle_low",
                    "Your data bundle is almost gone",
                    f"Only {_fmt(bundle['remaining'])} left, {bundle['days_left']} days to go.",
                )
            )
        elif not bundle["on_track"]:
            alerts.append(
                Alert(
                    "bundle_pace",
                    "Your bundle won't last at this pace",
                    f"It will run out around {bundle['runs_out']}, before {bundle['ends']}.",
                )
            )
    return alerts


def new_alerts(conn: sqlite3.Connection, now: int) -> list[Alert]:
    """Alerts not yet sent today; marks them as sent."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS alerts_sent (day TEXT, key TEXT, PRIMARY KEY (day, key))"
    )
    day = _today(now).isoformat()
    sent = {k for (k,) in conn.execute("SELECT key FROM alerts_sent WHERE day = ?", (day,))}
    fresh = [a for a in check_alerts(conn, now) if a.key not in sent]
    with conn:
        conn.executemany(
            "INSERT OR IGNORE INTO alerts_sent (day, key) VALUES (?, ?)",
            [(day, a.key) for a in fresh],
        )
    return fresh


def _run(argv: list[str]) -> None:
    subprocess.run(argv, check=False, timeout=10)


def notify(alerts: list[Alert], run: Callable[[list[str]], object] = _run) -> int:
    """Show desktop notifications. Returns how many were shown."""
    shown = 0
    for alert in alerts:
        try:
            run(["notify-send", "--app-name=megabyte-tracker", alert.title, alert.body])
        except (FileNotFoundError, subprocess.SubprocessError):
            return shown
        shown += 1
    return shown
