# SPDX-License-Identifier: GPL-3.0-or-later
from megabyte_tracker.models import UsageBucket


def test_bucket_total():
    bucket = UsageBucket("d", "mobile", 10100, "background", 0, 7200, 300, 200)
    assert bucket.total == 500
    assert bucket.kind == "measured"
