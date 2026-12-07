# SPDX-License-Identifier: GPL-3.0-or-later
from dataclasses import replace

import pytest

from megabyte_tracker import store
from megabyte_tracker.models import UsageBucket


@pytest.fixture
def conn():
    c = store.open_db(":memory:")
    yield c
    c.close()


def bucket(start, rx=100, tx=10, uid=10100):
    return UsageBucket("dev1", "mobile", uid, "background", start, 7200, rx, tx)


def totals(conn):
    return conn.execute("SELECT COUNT(*), SUM(rx), SUM(tx) FROM usage").fetchone()


def test_schema_created(conn):
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"devices", "usage", "app_names", "estimates"} <= names


def test_recollect_is_idempotent_and_grows_current_bucket(conn):
    buckets = [bucket(0), bucket(7200), bucket(14400)]
    assert store.save_buckets(conn, buckets) == 3
    assert store.save_buckets(conn, buckets) == 0
    assert totals(conn) == (3, 300, 30)

    grown = [*buckets[:2], replace(buckets[2], rx=500)]
    assert store.save_buckets(conn, grown) == 1
    assert totals(conn) == (3, 700, 30)


def test_older_smaller_value_never_shrinks_stored_bucket(conn):
    store.save_buckets(conn, [bucket(0, rx=500)])
    store.save_buckets(conn, [bucket(0, rx=100)])
    assert totals(conn)[1] == 500


def test_bucket_kind_is_stored(conn):
    store.save_buckets(conn, [bucket(0)])
    assert conn.execute("SELECT kind FROM usage").fetchone()[0] == "measured"


def test_app_labels_upsert_keeps_old_uids(conn):
    store.save_app_labels(conn, "dev1", {10100: "old.name", 10200: "gone.app"})
    store.save_app_labels(conn, "dev1", {10100: "new.name"})
    rows = dict(conn.execute("SELECT uid, label FROM app_names ORDER BY uid"))
    assert rows == {10100: "new.name", 10200: "gone.app"}


def test_save_device(conn):
    store.save_device(conn, "dev1", {"manufacturer": "T", "model": "M", "android": "11"}, 42)
    store.save_device(conn, "dev1", {"manufacturer": "T", "model": "M", "android": "12"}, 43)
    assert conn.execute("SELECT android, last_seen FROM devices").fetchall() == [("12", 43)]


@pytest.mark.parametrize("month", ["2026-13", "2026-1", "26-01", "abcd-ef"])
def test_estimate_month_format_validated(conn, month):
    with pytest.raises(ValueError):
        store.save_estimate(conn, month, 1)


def test_estimate_saved_and_replaced(conn):
    store.save_estimate(conn, "2026-03", 5)
    store.save_estimate(conn, "2026-03", 7)
    assert conn.execute("SELECT month, mobile_bytes, kind FROM estimates").fetchall() == [
        ("2026-03", 7, "estimated")
    ]


def test_default_db_path_uses_xdg(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    path = store.default_db_path()
    assert path == tmp_path / "megabyte-tracker" / "usage.sqlite"
    assert path.parent.is_dir()
