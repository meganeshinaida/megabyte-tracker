# SPDX-License-Identifier: GPL-3.0-or-later
import time

import pytest
from seed import ALL, MIB, seeded_db, ts

from megabyte_tracker import analysis


@pytest.fixture(autouse=True)
def lagos_time(monkeypatch):
    monkeypatch.setenv("TZ", "Africa/Lagos")  # UTC+1, no DST
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def conn():
    return seeded_db()


def test_top_apps_mobile_order_and_background(conn):
    apps = analysis.top_apps(conn, "mobile", *ALL)
    assert [a.label for a in apps] == [
        "Hotspot / tethering",
        "com.whatsapp",
        "com.zhiliaoapp.musically",
    ]
    tiktok = apps[2]
    assert (tiktok.total, tiktok.background) == (150 * MIB, 50 * MIB)


def test_top_apps_all_networks_and_limit(conn):
    apps = analysis.top_apps(conn, None, *ALL, limit=2)
    assert [(a.label, a.total) for a in apps] == [
        ("Hotspot / tethering", 2000 * MIB),
        ("com.whatsapp", 1100 * MIB),
    ]


def test_range_is_half_open(conn):
    start = ts(2026, 1, 10, 0)
    apps = analysis.top_apps(conn, "mobile", start, start)
    assert apps == []
    apps = analysis.top_apps(conn, "mobile", start, start + 1)
    assert [a.label for a in apps] == ["com.zhiliaoapp.musically"]


def test_totals_include_hotspot(conn):
    assert analysis.totals(conn, *ALL) == {
        "mobile": 2850 * MIB,
        "wifi": 400 * MIB,
        "hotspot": 2000 * MIB,
    }


def test_by_month(conn):
    assert analysis.by_month(conn, *ALL) == [
        ("2026-01", "mobile", 450 * MIB),
        ("2026-02", "mobile", 2400 * MIB),
        ("2026-02", "wifi", 400 * MIB),
    ]


def test_by_hour_uses_local_time(conn):
    hours = analysis.by_hour(conn, *ALL)
    assert len(hours) == 24
    assert hours[1] == 150 * MIB  # 00:00 UTC is 01:00 in Lagos
    assert hours[0] == 0


def test_top_days(conn):
    assert analysis.top_days(conn, *ALL, limit=2) == [
        ("2026-02-05", 2000 * MIB),
        ("2026-01-11", 300 * MIB),
    ]


def test_spikes_detects_outlier_day(conn):
    assert analysis.spikes(conn, *ALL) == [("2026-02-05", 2000 * MIB)]


def test_measured_range(conn):
    assert analysis.measured_range(conn) == (ts(2026, 1, 10, 0), ts(2026, 2, 9, 12))


def test_empty_database_is_safe():
    from megabyte_tracker import store

    empty = store.open_db(":memory:")
    assert analysis.top_apps(empty, "mobile", *ALL) == []
    assert analysis.totals(empty, *ALL) == {"mobile": 0, "wifi": 0, "hotspot": 0}
    assert analysis.spikes(empty, *ALL) == []
    assert analysis.measured_range(empty) is None


def test_hotspot_total_counts_mobile_data_only(conn):
    from seed import b, ts

    from megabyte_tracker import store

    store.save_buckets(conn, [b(-5, "wifi", "background", ts(2026, 2, 7, 12), 700)])
    assert analysis.totals(conn, *ALL)["hotspot"] == 2000 * MIB
