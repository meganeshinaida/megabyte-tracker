# SPDX-License-Identifier: GPL-3.0-or-later
"""Collect usage from a phone and store it."""

import hashlib
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from megabyte_tracker import store
from megabyte_tracker.phone import adb
from megabyte_tracker.phone.netstats import parse_uid_history
from megabyte_tracker.phone.packages import label_for_uid, parse_package_uids


@dataclass(frozen=True)
class CollectResult:
    device_id: str
    model: str
    buckets: int
    changed: int
    first_start: int
    last_start: int


def device_id_for(serial: str) -> str:
    """Stable, non-reversible id so the raw adb serial is never stored."""
    return hashlib.sha256(serial.encode()).hexdigest()[:12]


def collect_phone(
    conn: sqlite3.Connection,
    runner: adb.Runner,
    serial: str | None,
    now: int,
    save_raw: Path | None = None,
) -> CollectResult:
    found = adb.pick_device(runner, serial)
    device_id = device_id_for(found)
    info = adb.device_info(runner, found)
    netstats_text = adb.dump_uid_netstats(runner, found)
    packages_text = adb.dump_packages(runner, found)

    if save_raw is not None:
        save_raw.mkdir(parents=True, exist_ok=True, mode=0o700)
        (save_raw / f"{now}-netstats-uid.txt").write_text(netstats_text)
        (save_raw / f"{now}-packages.txt").write_text(packages_text)

    buckets = parse_uid_history(netstats_text, device_id)
    packages = parse_package_uids(packages_text)
    uids = {b.uid for b in buckets} | set(packages)
    labels = {uid: label_for_uid(uid, packages) for uid in uids}

    store.save_device(conn, device_id, info, now)
    store.save_app_labels(conn, device_id, labels)
    dropped = store.drop_missing(conn, device_id, buckets)
    changed = store.save_buckets(conn, buckets) + dropped

    starts = [b.start for b in buckets]
    return CollectResult(
        device_id=device_id,
        model=info.get("model", "phone"),
        buckets=len(buckets),
        changed=changed,
        first_start=min(starts, default=0),
        last_start=max(starts, default=0),
    )
