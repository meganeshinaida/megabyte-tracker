# SPDX-License-Identifier: GPL-3.0-or-later
"""Parse `adb shell dumpsys netstats --full --uid` output into usage buckets.

Only the `UID stats:` section is read. Android lists the same app/time bucket
under several "idents" (one per SIM, per default-network flag, per radio
subtype), so values for the same key are summed. Subscriber IDs and Wi-Fi
network names are never kept.
"""

import re
from collections import defaultdict

from megabyte_tracker.models import UsageBucket

_SECTION_START = "UID stats:"
_IDENT = re.compile(
    r"^\s*ident=\[\{type=(\w+).*?\]\s+uid=(-?\d+)\s+set=(\w+)\s+tag=(0x[0-9a-fA-F]+)"
)
_DURATION = re.compile(r"bucketDuration=(\d+)")
_BUCKET = re.compile(r"^\s*st=(\d+)\s+rb=(\d+)\s+rp=\d+\s+tb=(\d+)")

_NETWORKS = {"MOBILE": "mobile", "WIFI": "wifi"}
_STATES = {"DEFAULT": "background", "FOREGROUND": "foreground"}


class UnrecognisedFormat(ValueError):
    """The phone's stats exist but are printed in a layout this version can't read."""


def _uid_section(text: str) -> list[str]:
    lines = text.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.startswith(_SECTION_START))
    except StopIteration:
        return []
    section = []
    for line in lines[start + 1 :]:
        if line[:1].isalpha():  # next top-level section
            break
        section.append(line)
    return section


def parse_uid_history(text: str, device_id: str) -> list[UsageBucket]:
    totals: dict[tuple[str, int, str, int, int], list[int]] = defaultdict(lambda: [0, 0])
    current: tuple[str, int, str] | None = None
    duration = 0
    idents = known_types = 0

    for line in _uid_section(text):
        ident = _IDENT.match(line)
        if ident:
            net_type, uid, state, tag = ident.groups()
            idents += 1
            known_types += net_type in _NETWORKS
            if net_type in _NETWORKS and state in _STATES and int(tag, 16) == 0:
                current = (_NETWORKS[net_type], int(uid), _STATES[state])
            else:
                current = None
            continue
        if current is None:
            continue
        dur = _DURATION.search(line)
        if dur:
            duration = int(dur.group(1))
            continue
        bucket = _BUCKET.match(line)
        if bucket:
            start, rx, tx = (int(v) for v in bucket.groups())
            network, uid, state = current
            acc = totals[(network, uid, state, start, duration)]
            acc[0] += rx
            acc[1] += tx

    if idents and not known_types:
        raise UnrecognisedFormat(
            "This phone prints its data usage in a format megabyte-tracker can't read yet. "
            "Please open an issue with your Android version (and an anonymised sample)."
        )
    return [
        UsageBucket(device_id, network, uid, state, start, duration, rx, tx)
        for (network, uid, state, start, duration), (rx, tx) in sorted(totals.items())
    ]
