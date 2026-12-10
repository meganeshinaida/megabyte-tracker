# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from megabyte_tracker.phone import adb

HEADER = "List of devices attached\n"


def runner_with(devices_output: str, props: dict[str, str] | None = None):
    calls: list[list[str]] = []

    def run(argv: list[str]) -> str:
        calls.append(argv)
        if argv == ["devices"]:
            return devices_output
        if argv[-2:-1] == ["getprop"]:
            return (props or {}).get(argv[-1], "") + "\n"
        return ""

    run.calls = calls
    return run


def test_pick_single_device():
    assert adb.pick_device(runner_with(HEADER + "ABC123\tdevice\n\n")) == "ABC123"


def test_no_device_raises():
    with pytest.raises(adb.NoDevice):
        adb.pick_device(runner_with(HEADER + "\n"))


def test_unauthorized_raises():
    with pytest.raises(adb.Unauthorized, match="popup on the phone"):
        adb.pick_device(runner_with(HEADER + "ABC123\tunauthorized\n"))


def test_multiple_devices_requires_serial():
    two = HEADER + "AAA\tdevice\nBBB\tdevice\n"
    with pytest.raises(adb.MultipleDevices):
        adb.pick_device(runner_with(two))
    assert adb.pick_device(runner_with(two), serial="BBB") == "BBB"
    with pytest.raises(adb.NoDevice):
        adb.pick_device(runner_with(two), serial="CCC")


def test_adb_missing():
    def missing(argv):
        raise FileNotFoundError("adb")

    with pytest.raises(adb.AdbNotInstalled):
        adb.pick_device(missing)


def test_device_info_reads_props():
    run = runner_with(
        HEADER,
        {
            "ro.product.manufacturer": "TECNO",
            "ro.product.model": "TECNO KG7h",
            "ro.build.version.release": "11",
        },
    )
    assert adb.device_info(run, "S1") == {
        "manufacturer": "TECNO",
        "model": "TECNO KG7h",
        "android": "11",
    }
    assert run.calls[0][:3] == ["-s", "S1", "shell"]


def test_dump_commands_target_serial():
    run = runner_with(HEADER)
    adb.dump_uid_netstats(run, "S1")
    adb.dump_packages(run, "S1")
    assert run.calls == [
        ["-s", "S1", "shell", "dumpsys", "netstats", "--full", "--uid"],
        ["-s", "S1", "shell", "cmd", "package", "list", "packages", "-U"],
    ]


def test_daemon_lines_and_no_permissions():
    from megabyte_tracker.phone import adb

    out = (
        "* daemon not running; starting now at tcp:5037\n* daemon started successfully\n"
        "List of devices attached\nABC\tdevice\n"
    )
    assert adb.pick_device(lambda argv: out) == "ABC"
    bad = "List of devices attached\nABC\tno permissions (user in plugdev group); see [x]\n"
    try:
        adb.pick_device(lambda argv: bad)
    except adb.AdbError as exc:
        assert "permissions" in str(exc)
    else:
        raise AssertionError("expected AdbError")
