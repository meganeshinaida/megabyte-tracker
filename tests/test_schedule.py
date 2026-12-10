# SPDX-License-Identifier: GPL-3.0-or-later
from megabyte_tracker import schedule

SERVICE = "megabyte-tracker-collect.service"
TIMER = "megabyte-tracker-collect.timer"
SAMPLE_SERVICE = "megabyte-tracker-sample.service"
SAMPLE_TIMER = "megabyte-tracker-sample.timer"


def test_unit_files_content():
    units = schedule.unit_files("/home/u/.local/bin/mbt")
    assert set(units) == {SERVICE, TIMER, SAMPLE_SERVICE, SAMPLE_TIMER}
    assert "ExecStart=/home/u/.local/bin/mbt sample --notify" in units[SAMPLE_SERVICE]
    assert "OnUnitActiveSec=5min" in units[SAMPLE_TIMER]
    assert "ExecStart=/home/u/.local/bin/mbt collect --quiet --notify" in units[SERVICE]
    assert "Nice=15" in units[SERVICE]
    assert "OnCalendar=*-*-* 00/2:00:00" in units[TIMER]
    assert "Persistent=true" in units[TIMER]


def test_unit_files_quote_paths_with_spaces():
    units = schedule.unit_files("/home/u/My Tools/mbt")
    assert 'ExecStart="/home/u/My Tools/mbt" collect --quiet' in units[SERVICE]


def test_install_writes_units_and_enables_timer(tmp_path):
    calls = []
    schedule.install(tmp_path, "/x/mbt", run=calls.append)
    assert (tmp_path / SERVICE).read_text().startswith("[Unit]")
    assert (tmp_path / TIMER).exists()
    assert calls == [
        ["systemctl", "--user", "daemon-reload"],
        ["systemctl", "--user", "enable", "--now", TIMER, SAMPLE_TIMER],
    ]


def test_remove_disables_and_deletes(tmp_path):
    schedule.install(tmp_path, "/x/mbt", run=lambda argv: None)
    calls = []
    schedule.remove(tmp_path, run=calls.append)
    assert not (tmp_path / SERVICE).exists() and not (tmp_path / TIMER).exists()
    assert calls[0] == ["systemctl", "--user", "disable", "--now", TIMER, SAMPLE_TIMER]
    assert not (tmp_path / SAMPLE_TIMER).exists()
    assert calls[-1] == ["systemctl", "--user", "daemon-reload"]


def test_remove_when_not_installed_is_harmless(tmp_path):
    schedule.remove(tmp_path, run=lambda argv: None)
