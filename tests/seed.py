# SPDX-License-Identifier: GPL-3.0-or-later
"""A small, hand-checkable usage database for analysis tests."""

from datetime import UTC, datetime

from megabyte_tracker import store
from megabyte_tracker.models import UsageBucket

MIB = 2**20


def ts(*args) -> int:
    return int(datetime(*args, tzinfo=UTC).timestamp())


def b(uid, network, state, start, mib):
    return UsageBucket("dev1", network, uid, state, start, 7200, mib * MIB, 0)


SEED = [
    b(10290, "mobile", "foreground", ts(2026, 1, 10, 0), 100),
    b(10290, "mobile", "background", ts(2026, 1, 10, 0), 50),
    b(10146, "mobile", "background", ts(2026, 1, 11, 12), 300),
    b(-5, "mobile", "background", ts(2026, 2, 5, 12), 2000),
    *[b(10146, "mobile", "foreground", ts(2026, 2, d, 12), 100) for d in (6, 7, 8, 9)],
    b(10146, "wifi", "background", ts(2026, 2, 6, 14), 400),
]

LABELS = {10290: "com.zhiliaoapp.musically", 10146: "com.whatsapp", -5: "Hotspot / tethering"}

ALL = (ts(2026, 1, 1), ts(2027, 1, 1))


def seeded_db(path=":memory:"):
    conn = store.open_db(path)
    store.save_buckets(conn, SEED)
    store.save_app_labels(conn, "dev1", LABELS)
    return conn
