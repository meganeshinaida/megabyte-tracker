# SPDX-License-Identifier: GPL-3.0-or-later
from fakes import SERIAL, fake_runner

from megabyte_tracker import store
from megabyte_tracker.collect import collect_phone


def all_text_values(conn):
    values = []
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        for row in conn.execute(f"SELECT * FROM {table}"):
            values += [str(v) for v in row]
    return values


def test_collect_phone_end_to_end():
    conn = store.open_db(":memory:")
    result = collect_phone(conn, fake_runner(), serial=None, now=1796300000)

    assert result.model == "TECNO KG7h"
    assert result.buckets == 4
    assert result.changed == 4
    assert result.first_start == 1796263200
    assert result.last_start == 1796277600

    labels = dict(conn.execute("SELECT uid, label FROM app_names"))
    assert labels[10146] == "com.whatsapp"
    assert labels[-5] == "Hotspot / tethering"
    assert conn.execute("SELECT model, last_seen FROM devices").fetchone() == (
        "TECNO KG7h",
        1796300000,
    )
    assert not any(SERIAL in v for v in all_text_values(conn))


def test_collect_twice_changes_nothing_the_second_time():
    conn = store.open_db(":memory:")
    collect_phone(conn, fake_runner(), serial=None, now=1)
    again = collect_phone(conn, fake_runner(), serial=None, now=2)
    assert again.changed == 0
    assert conn.execute("SELECT COUNT(*) FROM usage").fetchone()[0] == 4


def test_uninstalled_app_moves_to_removed_without_double_count():
    from fakes import FIXTURES

    conn = store.open_db(":memory:")
    collect_phone(conn, fake_runner(), serial=None, now=1)
    before = conn.execute("SELECT SUM(rx + tx) FROM usage").fetchone()[0]

    # Android moves an uninstalled app's history (uid 10290) into uid -4.
    text = (FIXTURES / "netstats_uid_android11.txt").read_text().replace("uid=10290", "uid=-4")
    run = fake_runner()

    def runner(argv):
        return text if "netstats" in argv else run(argv)

    collect_phone(conn, runner, serial=None, now=2)
    after = conn.execute("SELECT SUM(rx + tx) FROM usage").fetchone()[0]
    assert after == before
    uids = {u for (u,) in conn.execute("SELECT DISTINCT uid FROM usage")}
    assert 10290 not in uids and -4 in uids


def test_rows_older_than_the_dump_are_kept():
    from megabyte_tracker.models import UsageBucket

    conn = store.open_db(":memory:")
    result = collect_phone(conn, fake_runner(), serial=None, now=1)
    old = UsageBucket(result.device_id, "mobile", 10999, "background", 1000, 7200, 5, 5)
    store.save_buckets(conn, [old])
    collect_phone(conn, fake_runner(), serial=None, now=2)
    assert conn.execute("SELECT COUNT(*) FROM usage WHERE uid = 10999").fetchone()[0] == 1
