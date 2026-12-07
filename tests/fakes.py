# SPDX-License-Identifier: GPL-3.0-or-later
"""Test helpers: a fake adb runner serving the synthetic fixtures."""

from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
SERIAL = "FAKESERIAL123"

PROPS = {
    "ro.product.manufacturer": "TECNO MOBILE LIMITED",
    "ro.product.model": "TECNO KG7h",
    "ro.build.version.release": "11",
}


def fake_runner(devices: str = f"List of devices attached\n{SERIAL}\tdevice\n"):
    def run(argv: list[str]) -> str:
        if argv == ["devices"]:
            return devices
        if "getprop" in argv:
            return PROPS.get(argv[-1], "") + "\n"
        if "netstats" in argv:
            return (FIXTURES / "netstats_uid_android11.txt").read_text()
        if "packages" in argv:
            return (FIXTURES / "packages.txt").read_text()
        raise AssertionError(f"unexpected adb call {argv}")

    return run
