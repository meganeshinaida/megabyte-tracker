# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the yearly "Wrapped" recap from stored usage.

Everything is measured, except `year_estimate`, which adds the user's own
carrier figures for months the phone no longer remembers.
"""

import sqlite3
from datetime import date, datetime

from megabyte_tracker import analysis

NIGHT_HOURS = range(0, 6)


def pick_persona(
    *,
    hotspot_share: float,
    night_owl_share: float,
    top_background_share: float,
    wifi_total: int,
    mobile_total: int,
) -> str:
    if hotspot_share >= 0.4:
        return "The Generous Host"
    if night_owl_share >= 0.3:
        return "Night Owl"
    if top_background_share >= 0.5:
        return "Background Binger"
    if wifi_total > mobile_total:
        return "Wi-Fi Loyalist"
    return "Everyday Scroller"


def _year_bounds(year: int) -> tuple[int, int]:
    return int(datetime(year, 1, 1).timestamp()), int(datetime(year + 1, 1, 1).timestamp())


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def _year_estimate(conn, year: int, measured_months: set[str], mobile_total: int):
    rows = conn.execute(
        "SELECT month, mobile_bytes FROM estimates WHERE month LIKE ? ORDER BY month",
        (f"{year}-%",),
    ).fetchall()
    extra = [(m, b) for m, b in rows if m not in measured_months]
    if not extra:
        return None
    return {
        "mobile_total": mobile_total + sum(b for _, b in extra),
        "months_estimated": [m for m, _ in extra],
        "kind": "estimated",
    }


def build_recap(conn: sqlite3.Connection, year: int, now: int) -> dict:
    start, end = _year_bounds(year)
    end = min(end, max(now + 86400, start))
    first_last = conn.execute(
        "SELECT MIN(start), MAX(start) FROM usage WHERE kind = 'measured' AND start >= ? "
        "AND start < ?",
        (start, end),
    ).fetchone()

    t = analysis.totals(conn, start, end)
    mobile, wifi, hotspot = t["mobile"], t["wifi"], t["hotspot"]

    apps = [
        a
        for a in analysis.top_apps(conn, None, start, end, limit=50)
        if a.uid != analysis.HOTSPOT_UID
    ][:5]
    mobile_apps = [
        a
        for a in analysis.top_apps(conn, "mobile", start, end, limit=5)
        if a.uid != analysis.HOTSPOT_UID
    ]

    hours = analysis.by_hour(conn, start, end, "mobile")
    months = [(m, b) for m, n, b in analysis.by_month(conn, start, end) if n == "mobile"]
    days = analysis.top_days(conn, start, end, "mobile", limit=1)

    top_bg = apps[0].background / apps[0].total if apps and apps[0].total else 0.0
    hotspot_share = hotspot / mobile if mobile else 0
    night_share = sum(hours[h] for h in NIGHT_HOURS) / mobile if mobile else 0

    if first_last[0] is None:
        measured_from = measured_to = None
        measured_days = 0
    else:
        measured_from, measured_to = _iso(first_last[0]), _iso(first_last[1])
        measured_days = (
            date.fromisoformat(measured_to) - date.fromisoformat(measured_from)
        ).days + 1

    busiest = max(months, key=lambda mb: mb[1], default=None)
    return {
        "year": year,
        "measured_from": measured_from,
        "measured_to": measured_to,
        "measured_days": measured_days,
        "mobile_total": mobile,
        "wifi_total": wifi,
        "hotspot_total": hotspot,
        "hotspot_share": hotspot_share,
        "top_apps": [
            {
                "label": a.label,
                "total": a.total,
                "background_share": a.background / a.total if a.total else 0,
            }
            for a in apps
        ],
        "top_mobile_app": mobile_apps[0].label if mobile_apps else None,
        "night_owl_share": night_share,
        "busiest_month": {"month": busiest[0], "total": busiest[1]} if busiest else None,
        "biggest_day": {"date": days[0][0], "total": days[0][1]} if days else None,
        "persona": pick_persona(
            hotspot_share=hotspot_share,
            night_owl_share=night_share,
            top_background_share=top_bg,
            wifi_total=wifi,
            mobile_total=mobile,
        ),
        "year_estimate": _year_estimate(conn, year, {m for m, _ in months}, mobile),
    }
