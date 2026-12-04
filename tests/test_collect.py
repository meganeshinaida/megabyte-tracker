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
