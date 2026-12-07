# SPDX-License-Identifier: GPL-3.0-or-later
import time

import pytest
from seed import MIB, seeded_db

from megabyte_tracker import recap, store

NOW = 1798000000


@pytest.fixture(autouse=True)
def lagos_time(monkeypatch):
    monkeypatch.setenv("TZ", "Africa/Lagos")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_recap_measured_window():
    data = recap.build_recap(seeded_db(), 2026, NOW)
    assert data["year"] == 2026
    assert data["measured_from"] == "2026-01-10"
    assert data["measured_to"] == "2026-02-09"
    assert data["measured_days"] == 31
    assert data["mobile_total"] == 2850 * MIB
    assert data["wifi_total"] == 400 * MIB
    assert data["hotspot_total"] == 2000 * MIB
    assert data["hotspot_share"] == pytest.approx(2000 / 2850)


def test_recap_highlights():
    data = recap.build_recap(seeded_db(), 2026, NOW)
    assert [a["label"] for a in data["top_apps"]] == [
        "com.whatsapp",
        "com.zhiliaoapp.musically",
    ]  # hotspot is not an app; it has its own slide
    assert data["top_apps"][0]["total"] == 1100 * MIB
    assert data["top_mobile_app"] == "com.whatsapp"
    assert data["night_owl_share"] == pytest.approx(150 / 2850)
    assert data["busiest_month"] == {"month": "2026-02", "total": 2400 * MIB}
    assert data["biggest_day"] == {"date": "2026-02-05", "total": 2000 * MIB}
    assert data["persona"] == "The Generous Host"


@pytest.mark.parametrize(
    ("kwargs", "persona"),
    [
        ({"hotspot_share": 0.5, "night_owl_share": 0.9}, "The Generous Host"),
        ({"hotspot_share": 0.1, "night_owl_share": 0.3}, "Night Owl"),
        ({"top_background_share": 0.6}, "Background Binger"),
        ({"wifi_total": 10, "mobile_total": 5}, "Wi-Fi Loyalist"),
        ({}, "Everyday Scroller"),
    ],
)
def test_persona_rules_order(kwargs, persona):
    base = {
        "hotspot_share": 0.0,
        "night_owl_share": 0.0,
        "top_background_share": 0.0,
        "wifi_total": 0,
        "mobile_total": 1,
    }
    assert recap.pick_persona(**(base | kwargs)) == persona


def test_year_estimate_only_fills_unmeasured_months():
    conn = seeded_db()
    store.save_estimate(conn, "2026-01", 999 * MIB)  # measured month: ignored
    store.save_estimate(conn, "2026-03", 1000 * MIB)
    store.save_estimate(conn, "2025-12", 5000 * MIB)  # other year: ignored
    est = recap.build_recap(conn, 2026, NOW)["year_estimate"]
    assert est == {
        "mobile_total": 3850 * MIB,
        "months_estimated": ["2026-03"],
        "kind": "estimated",
    }


def test_no_estimates_means_null():
    assert recap.build_recap(seeded_db(), 2026, NOW)["year_estimate"] is None


def test_recap_empty_year():
    data = recap.build_recap(store.open_db(":memory:"), 2026, NOW)
    assert data["measured_days"] == 0
    assert data["mobile_total"] == 0
    assert data["top_apps"] == []
    assert data["top_mobile_app"] is None
    assert data["biggest_day"] is None
    assert data["busiest_month"] is None
    assert data["hotspot_share"] == 0
