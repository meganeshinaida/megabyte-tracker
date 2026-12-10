# SPDX-License-Identifier: GPL-3.0-or-later
"""Collect automatically every 2 hours with a systemd user timer.

The phone only keeps a rolling window of history, so regular collection is
what lets megabyte-tracker build a full year. When no phone is connected the
run does nothing.
"""

import subprocess
from collections.abc import Callable
from pathlib import Path

NAME = "megabyte-tracker-collect"
SERVICE = f"{NAME}.service"
TIMER = f"{NAME}.timer"

Run = Callable[[list[str]], object]


def default_unit_dir() -> Path:
    return Path.home() / ".config" / "systemd" / "user"


def _systemctl(argv: list[str]) -> None:
    subprocess.run(argv, check=True)


def _quote(path: str) -> str:
    return f'"{path}"' if any(c.isspace() for c in path) else path


def unit_files(mbt_path: str) -> dict[str, str]:
    service = f"""[Unit]
Description=megabyte-tracker: collect phone data usage

[Service]
Type=oneshot
ExecStart={_quote(mbt_path)} collect --quiet --notify
Nice=15
IOSchedulingClass=idle
"""
    timer = """[Unit]
Description=megabyte-tracker: collect every 2 hours

[Timer]
OnCalendar=*-*-* 00/2:00:00
Persistent=true
RandomizedDelaySec=300

[Install]
WantedBy=timers.target
"""
    return {SERVICE: service, TIMER: timer}


def install(unit_dir: Path, mbt_path: str, run: Run = _systemctl) -> None:
    unit_dir.mkdir(parents=True, exist_ok=True)
    for name, content in unit_files(mbt_path).items():
        (unit_dir / name).write_text(content)
    run(["systemctl", "--user", "daemon-reload"])
    run(["systemctl", "--user", "enable", "--now", TIMER])


def remove(unit_dir: Path, run: Run = _systemctl) -> None:
    if (unit_dir / TIMER).exists():
        run(["systemctl", "--user", "disable", "--now", TIMER])
    for name in (SERVICE, TIMER):
        (unit_dir / name).unlink(missing_ok=True)
    run(["systemctl", "--user", "daemon-reload"])
