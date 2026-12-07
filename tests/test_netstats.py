# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest

from megabyte_tracker.phone.netstats import parse_uid_history

FIXTURE = Path(__file__).parent / "fixtures" / "netstats_uid_android11.txt"


@pytest.fixture
def buckets():
    return parse_uid_history(FIXTURE.read_text(), device_id="dev1")


def find(buckets, **kw):
    return [b for b in buckets if all(getattr(b, k) == v for k, v in kw.items())]


def test_parses_mobile_foreground_bucket(buckets):
    (b,) = find(buckets, uid=10290, start=1796270400)
    assert b.network == "mobile"
    assert b.state == "foreground"
    assert b.duration == 7200
    assert (b.rx, b.tx) == (1000, 200)
    assert b.device_id == "dev1"


def test_duplicate_idents_are_summed(buckets):
    matches = find(buckets, uid=10290, start=1796277600)
    assert len(matches) == 1
    assert (matches[0].rx, matches[0].tx) == (3000 + 500, 400 + 50)


def test_wifi_bucket_is_background(buckets):
    (b,) = find(buckets, uid=10146, network="wifi")
    assert b.state == "background"
    assert (b.rx, b.tx) == (70000, 7000)


def test_skips_vpn_set_all_and_other_sections(buckets):
    totals = {b.rx for b in buckets}
    assert 88888 not in totals  # VPN
    assert 77777 not in totals  # set=ALL
    assert 999999 not in totals  # Dev stats section
    assert 66666 not in totals  # UID tag stats section
    assert len(buckets) == 4


def test_tethering_uid_kept(buckets):
    (b,) = find(buckets, uid=-5)
    assert b.state == "background"
    assert b.total == 5_250_000


def test_no_subscriber_id_leaks(buckets):
    assert "000000000000001" not in repr(buckets)


def test_empty_input_returns_no_buckets():
    assert parse_uid_history("", device_id="x") == []


def test_unrecognised_format_raises():
    from megabyte_tracker.phone.netstats import UnrecognisedFormat

    text = (
        "UID stats:\n"
        "  ident=[{type=0, ratType=13, metered=true}] uid=10290 set=FOREGROUND tag=0x0\n"
        "    NetworkStatsHistory: bucketDuration=7200\n"
        "      st=1796270400 rb=1000 rp=4 tb=200 tp=2 op=0\n"
    )
    with pytest.raises(UnrecognisedFormat):
        parse_uid_history(text, device_id="x")
