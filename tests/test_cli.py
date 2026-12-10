# SPDX-License-Identifier: GPL-3.0-or-later
import pytest
from fakes import fake_runner

from megabyte_tracker import cli
from megabyte_tracker.phone import adb

NO_DEVICE = "List of devices attached\n\n"


@pytest.fixture
def db(tmp_path):
    return str(tmp_path / "usage.sqlite")


def use_runner(monkeypatch, runner):
    monkeypatch.setattr(adb, "run_adb", runner)


def test_collect_quiet_no_device_exits_zero(monkeypatch, db, capsys):
    use_runner(monkeypatch, fake_runner(NO_DEVICE))
    assert cli.main(["collect", "--quiet", "--db", db]) == 0
    assert capsys.readouterr().out == ""


def test_collect_no_device_exits_two_with_message(monkeypatch, db, capsys):
    use_runner(monkeypatch, fake_runner(NO_DEVICE))
    assert cli.main(["collect", "--db", db]) == 2
    assert "No phone found" in capsys.readouterr().err


def test_collect_unauthorized_exits_two_even_when_quiet(monkeypatch, db, capsys):
    use_runner(monkeypatch, fake_runner("List of devices attached\nX\tunauthorized\n"))
    assert cli.main(["collect", "--quiet", "--db", db]) == 2
    assert "Allow" in capsys.readouterr().err


def test_collect_prints_summary(monkeypatch, db, capsys):
    use_runner(monkeypatch, fake_runner())
    assert cli.main(["collect", "--db", db]) == 0
    out = capsys.readouterr().out
    assert "Collected 4 buckets from TECNO KG7h" in out
    assert "4 new/updated" in out


def test_collect_save_raw_writes_dumps(monkeypatch, db, tmp_path):
    use_runner(monkeypatch, fake_runner())
    raw = tmp_path / "raw"
    assert cli.main(["collect", "--db", db, "--save-raw", str(raw)]) == 0
    names = sorted(p.name for p in raw.iterdir())
    assert len(names) == 2
    assert any("netstats" in n for n in names) and any("packages" in n for n in names)


def test_top_prints_table(tmp_path, capsys):
    from seed import seeded_db

    db = tmp_path / "seeded.sqlite"
    seeded_db(db).close()
    assert cli.main(["top", "--db", str(db), "--days", "all"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split() == ["App", "MB", "Background"]
    assert lines[1].startswith("Hotspot / tethering")
    assert "2000" in lines[1] and "100%" in lines[1]


def test_top_rejects_bad_days(tmp_path, capsys):
    with pytest.raises(SystemExit):
        cli.main(["top", "--db", str(tmp_path / "x.sqlite"), "--days", "-3"])


def test_estimate_stores_gigabytes(tmp_path, capsys):
    db = tmp_path / "e.sqlite"
    assert cli.main(["estimate", "2026-03", "--mobile-gb", "30", "--db", str(db)]) == 0
    from megabyte_tracker import store

    row = store.open_db(db).execute("SELECT month, mobile_bytes FROM estimates").fetchone()
    assert row == ("2026-03", 30 * 2**30)


def test_estimate_bad_month_exits_two(tmp_path, capsys):
    db = str(tmp_path / "e.sqlite")
    assert cli.main(["estimate", "2026-13", "--mobile-gb", "1", "--db", db]) == 2
    assert "2026-03" in capsys.readouterr().err


def test_recap_prints_summary(tmp_path, capsys):
    from seed import seeded_db

    db = tmp_path / "r.sqlite"
    seeded_db(db).close()
    assert cli.main(["recap", "2026", "--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "Your 2026" in out and "Generous Host" in out and "recap.html?year=2026" in out


def test_schedule_install_and_remove(monkeypatch, tmp_path, capsys):
    from megabyte_tracker import schedule

    calls = []
    monkeypatch.setattr(schedule, "_systemctl", calls.append)
    monkeypatch.setattr(schedule, "default_unit_dir", lambda: tmp_path)
    assert cli.main(["schedule", "install"]) == 0
    assert (tmp_path / schedule.TIMER).exists()
    assert "every 2 hours" in capsys.readouterr().out
    assert cli.main(["schedule", "remove"]) == 0
    assert not (tmp_path / schedule.TIMER).exists()


def test_collect_unrecognised_format_exits_two(monkeypatch, db, capsys):
    run = fake_runner()
    bad = "UID stats:\n  ident=[{type=0}] uid=1 set=DEFAULT tag=0x0\n      st=1 rb=1 rp=1 tb=1\n"
    use_runner(monkeypatch, lambda argv: bad if "netstats" in argv else run(argv))
    assert cli.main(["collect", "--quiet", "--db", db]) == 2
    assert "format" in capsys.readouterr().err


def test_bundle_set_show_clear(tmp_path, capsys):
    db = str(tmp_path / "b.sqlite")
    assert cli.main(["bundle", "set", "10", "--start", "2026-12-01", "--db", db]) == 0
    assert cli.main(["bundle", "--db", db]) == 0
    assert "left" in capsys.readouterr().out
    assert cli.main(["bundle", "set", "0", "--db", db]) == 2
    assert cli.main(["bundle", "clear", "--db", db]) == 0
    capsys.readouterr()
    assert cli.main(["bundle", "--db", db]) == 0
    assert "mbt bundle set" in capsys.readouterr().out


def test_today_runs_on_empty_db(tmp_path, capsys):
    assert cli.main(["today", "--db", str(tmp_path / "t.sqlite")]) == 0
    assert "Today" in capsys.readouterr().out


def test_collect_notify_sends_new_alerts(monkeypatch, db):
    from megabyte_tracker import daily

    use_runner(monkeypatch, fake_runner())
    shown = []
    monkeypatch.setattr(daily, "new_alerts", lambda conn, now: [daily.Alert("k", "T", "B")])
    monkeypatch.setattr(daily, "notify", lambda alerts: shown.extend(alerts) or len(alerts))
    assert cli.main(["collect", "--quiet", "--notify", "--db", db]) == 0
    assert [a.key for a in shown] == ["k"]


def test_laptop_and_name_commands(tmp_path, capsys):
    db = str(tmp_path / "x.sqlite")
    assert cli.main(["laptop", "--db", db]) == 0
    assert "No laptop data yet" in capsys.readouterr().out
    assert cli.main(["name", "aa:bb:cc:dd:ee:ff", "Paul's phone", "--db", db]) == 0
    assert cli.main(["name", "paul", "x", "--db", db]) == 2


def test_database_errors_are_friendly(tmp_path, capsys):
    folder = tmp_path / "not-a-db"
    folder.mkdir()
    assert cli.main(["today", "--db", str(folder)]) == 2
    assert "mbt:" in capsys.readouterr().err
