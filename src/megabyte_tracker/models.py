# SPDX-License-Identifier: GPL-3.0-or-later
"""Core data model shared by every layer."""

from dataclasses import dataclass
from typing import Literal

Network = Literal["mobile", "wifi"]
State = Literal["background", "foreground"]
Kind = Literal["measured", "estimated"]


@dataclass(frozen=True)
class UsageBucket:
    """Bytes used by one app (uid) on one network type during one time bucket.

    `start` is a UTC unix timestamp in seconds; `duration` is in seconds.
    """

    device_id: str
    network: Network
    uid: int
    state: State
    start: int
    duration: int
    rx: int
    tx: int
    kind: Kind = "measured"

    @property
    def total(self) -> int:
        return self.rx + self.tx
