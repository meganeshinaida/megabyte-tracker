# SPDX-License-Identifier: GPL-3.0-or-later
"""Map Android UIDs to human-readable app labels."""

import re

_LINE = re.compile(r"^package:(\S+)\s+uid:(\d+)")

SPECIAL_UIDS = {
    -5: "Hotspot / tethering",
    -4: "Removed apps",
    0: "Kernel / root",
    1000: "Android system",
}


def parse_package_uids(text: str) -> dict[int, list[str]]:
    """Parse `adb shell cmd package list packages -U` output."""
    result: dict[int, list[str]] = {}
    for line in text.splitlines():
        match = _LINE.match(line.strip())
        if match:
            result.setdefault(int(match.group(2)), []).append(match.group(1))
    return {uid: sorted(names) for uid, names in result.items()}


def label_for_uid(uid: int, packages: dict[int, list[str]]) -> str:
    if uid in SPECIAL_UIDS:
        return SPECIAL_UIDS[uid]
    if uid >= 100000:  # another Android user, such as a work profile
        return f"{label_for_uid(uid % 100000, packages)} (work profile)"
    names = packages.get(uid)
    if not names:
        return f"Unknown app (uid {uid})"
    if len(names) == 1:
        return names[0]
    return f"{names[0]} (+{len(names) - 1} shared)"
