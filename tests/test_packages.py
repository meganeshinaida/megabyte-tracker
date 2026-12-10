# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest

from megabyte_tracker.phone.packages import label_for_uid, parse_package_uids

FIXTURE = Path(__file__).parent / "fixtures" / "packages.txt"


@pytest.fixture
def packages():
    return parse_package_uids(FIXTURE.read_text())


def test_parse_package_uids(packages):
    assert packages[10146] == ["com.whatsapp"]
    assert packages[10050] == ["com.example.shared.a", "com.example.shared.b"]


@pytest.mark.parametrize(
    ("uid", "label"),
    [
        (-5, "Hotspot / tethering"),
        (-4, "Removed apps"),
        (0, "Kernel / root"),
        (1000, "Android system"),
        (10146, "com.whatsapp"),
        (10050, "com.example.shared.a (+1 shared)"),
        (12345, "Unknown app (uid 12345)"),
    ],
)
def test_label_for_special_and_unknown_uids(packages, uid, label):
    assert label_for_uid(uid, packages) == label


def test_work_profile_uid_uses_main_app_name():
    from megabyte_tracker.phone.packages import label_for_uid

    assert label_for_uid(1010123, {10123: ["com.whatsapp"]}) == "com.whatsapp (work profile)"
