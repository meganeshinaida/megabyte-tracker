# SPDX-License-Identifier: GPL-3.0-or-later
"""Thin wrapper around the `adb` command with friendly errors."""

import subprocess
from collections.abc import Callable

Runner = Callable[[list[str]], str]


class AdbError(Exception):
    """Base class for problems talking to the phone."""


class AdbNotInstalled(AdbError):
    def __init__(self) -> None:
        super().__init__(
            "adb is not installed. Install it with `sudo apt install adb` "
            "or Google's platform-tools, then try again."
        )


class NoDevice(AdbError):
    pass


class Unauthorized(AdbError):
    pass


class MultipleDevices(AdbError):
    pass


def run_adb(argv: list[str]) -> str:
    result = subprocess.run(["adb", *argv], capture_output=True, text=True, timeout=120, check=True)
    return result.stdout


def _call(runner: Runner, argv: list[str]) -> str:
    try:
        return runner(argv)
    except FileNotFoundError as exc:
        raise AdbNotInstalled() from exc
    except subprocess.CalledProcessError as exc:
        raise AdbError(f"adb failed: {(exc.stderr or exc.stdout or '').strip()}") from exc
    except subprocess.TimeoutExpired as exc:
        raise AdbError("adb timed out talking to the phone.") from exc


def pick_device(runner: Runner, serial: str | None = None) -> str:
    """Return the serial of the phone to read, or raise a clear error."""
    output = _call(runner, ["devices"])
    states: dict[str, str] = {}
    for line in output.splitlines():
        parts = line.split()
        if line.startswith(("*", "List of")) or len(parts) < 2:
            continue  # adb daemon messages and the header
        if len(parts) >= 2:
            states[parts[0]] = parts[1]

    if serial is not None:
        states = {s: st for s, st in states.items() if s == serial}

    if not states:
        raise NoDevice(
            "No phone found. Plug it in with USB debugging on "
            "(Settings → System → Developer options → USB debugging)."
        )
    if len(states) > 1:
        raise MultipleDevices(
            "More than one phone is connected. Choose one with --serial: " + ", ".join(states)
        )
    ((found, state),) = states.items()
    if state == "unauthorized":
        raise Unauthorized(
            "The phone has not allowed this computer yet. Unlock it and tap Allow on the "
            "'Allow USB debugging?' popup on the phone."
        )
    if state == "no":  # "no permissions"
        raise AdbError(
            "This computer may not use the phone over USB yet (no permissions). "
            "Install the Android udev rules (`sudo apt install android-sdk-platform-tools-common`) "
            "and reconnect the phone."
        )
    if state != "device":
        raise AdbError(f"The phone is in state '{state}'. Reconnect it and try again.")
    return found


def _shell(runner: Runner, serial: str, *args: str) -> str:
    return _call(runner, ["-s", serial, "shell", *args])


def device_info(runner: Runner, serial: str) -> dict[str, str]:
    props = {
        "manufacturer": "ro.product.manufacturer",
        "model": "ro.product.model",
        "android": "ro.build.version.release",
    }
    return {key: _shell(runner, serial, "getprop", prop).strip() for key, prop in props.items()}


def dump_uid_netstats(runner: Runner, serial: str) -> str:
    return _shell(runner, serial, "dumpsys", "netstats", "--full", "--uid")


def dump_packages(runner: Runner, serial: str) -> str:
    return _shell(runner, serial, "cmd", "package", "list", "packages", "-U")
