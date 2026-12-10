# SPDX-License-Identifier: GPL-3.0-or-later
import time

import pytest
from seed import MIB, b, ts

from megabyte_tracker import daily, store

NOW = ts(2026, 3, 10, 15)  # 16:00 in Lagos


@pytest.fixture(autouse=True)
def lagos_time(monkeypatch):
    monkeypatch.setenv("TZ", "Africa/Lagos")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def conn():
    c = store.open_db(":memory:")
    history = [b(10146, "mobile", "foreground", ts(2026, 2, 24 + d, 12), 100) for d in range(5)]
    history += [b(10146, "mobile", "foreground", ts(2026, 3, d, 12), 100) for d in range(1, 10)]
    today = [
        b(10290, "mobile", "background", ts(2026, 3, 10, 8), 400),
        b(-5, "mobile", "background", ts(2026, 3, 10, 10), 1200),
        b(10146, "mobile", "foreground", ts(2026, 3, 10, 12), 50),
    ]
    store.save_buckets(c, history + today)
    store.save_app_labels(
        c,
        "dev1",
        {10146: "com.whatsapp", 10290: "com.zhiliaoapp.musically", -5: "Hotspot / tethering"},
    )
    return c


def test_today_report(conn):
    r = daily.today_report(conn, NOW)
    assert r["date"] == "2026-03-10"
    assert r["mobile"] == 1650 * MIB
    assert r["typical_day"] == 100 * MIB
    assert r["hotspot"] == 1200 * MIB
    assert r["top_apps"][0]["label"] == "Hotspot / tethering"
    assert r["bundle"] is None


def test_bundle_on_track(conn):
    daily.set_bundle(conn, size_gb=10, start="2026-03-01", days=30)
    s = daily.bundle_status(conn, NOW)
    assert s["used"] == 2550 * MIB
    assert s["remaining"] == (10240 - 2550) * MIB
    assert s["ends"] == "2026-03-31"
    assert s["days_left"] == 21
    assert s["on_track"] is True


def test_bundle_running_out_early(conn):
    daily.set_bundle(conn, size_gb=3, start="2026-03-01", days=30)
    s = daily.bundle_status(conn, NOW)
    assert s["on_track"] is False
    assert s["runs_out"] == "2026-03-12"


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"size_gb": 0, "start": "2026-03-01", "days": 30}, "size"),
        ({"size_gb": 5, "start": "2026-3-1x", "days": 30}, "date"),
        ({"size_gb": 5, "start": "2026-03-01", "days": 0}, "days"),
    ],
)
def test_bundle_validation(conn, kwargs, message):
    with pytest.raises(ValueError, match=message):
        daily.set_bundle(conn, **kwargs)


def test_clear_bundle(conn):
    daily.set_bundle(conn, size_gb=10, start="2026-03-01", days=30)
    daily.clear_bundle(conn)
    assert daily.bundle_status(conn, NOW) is None


def test_alerts(conn):
    daily.set_bundle(conn, size_gb=3, start="2026-03-01", days=30)
    keys = {a.key for a in daily.check_alerts(conn, NOW)}
    assert keys == {"spike", "background:com.zhiliaoapp.musically", "hotspot", "bundle_pace"}


def test_quiet_day_has_no_alerts():
    c = store.open_db(":memory:")
    store.save_buckets(c, [b(10146, "mobile", "foreground", ts(2026, 3, 10, 12), 50)])
    assert daily.check_alerts(c, NOW) == []


def test_new_alerts_are_sent_once_per_day(conn):
    first = daily.new_alerts(conn, NOW)
    assert len(first) == 3
    assert daily.new_alerts(conn, NOW + 3600) == []


def test_notify_uses_notify_send():
    calls = []
    sent = daily.notify([daily.Alert("spike", "Unusual day", "1.6 GB so far")], run=calls.append)
    assert sent == 1
    assert calls == [["notify-send", "--app-name=megabyte-tracker", "Unusual day", "1.6 GB so far"]]


def test_notify_without_notify_send_is_silent():
    def missing(argv):
        raise FileNotFoundError

    assert daily.notify([daily.Alert("spike", "t", "b")], run=missing) == 0
