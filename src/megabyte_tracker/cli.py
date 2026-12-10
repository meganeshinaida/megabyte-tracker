# SPDX-License-Identifier: GPL-3.0-or-later
"""Command line entry point: `mbt`."""

import argparse
import sys
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from megabyte_tracker import __version__, analysis, daily, laptop, store
from megabyte_tracker.collect import collect_phone
from megabyte_tracker.phone import adb
from megabyte_tracker.phone.netstats import UnrecognisedFormat


def _date(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%-d %b")


def _open(args: argparse.Namespace):
    return store.open_db(args.db or store.default_db_path())


def cmd_collect(args: argparse.Namespace) -> int:
    conn = _open(args)
    try:
        result = collect_phone(
            conn,
            adb.run_adb,
            serial=args.serial,
            now=int(time.time()),
            save_raw=Path(args.save_raw) if args.save_raw else None,
        )
        if args.notify:
            daily.notify(daily.new_alerts(conn, int(time.time())))
    except adb.NoDevice as exc:
        if args.quiet:
            return 0
        print(exc, file=sys.stderr)
        return 2
    except (adb.AdbError, UnrecognisedFormat) as exc:
        print(exc, file=sys.stderr)
        return 2
    finally:
        conn.close()

    if not args.quiet:
        span = (
            f" ({_date(result.first_start)} – {_date(result.last_start)})" if result.buckets else ""
        )
        print(
            f"Collected {result.buckets} buckets from {result.model}{span}, "
            f"{result.changed} new/updated."
        )
    return 0


def _days(value: str) -> str:
    if value == "all" or (value.isdigit() and int(value) > 0):
        return value
    raise argparse.ArgumentTypeError("use a positive number of days or 'all'")


def _window(days: str) -> tuple[int, int]:
    if days == "all":
        return 0, 2**62
    now = int(time.time())
    return now - int(days) * 86400, now + 86400


def cmd_top(args: argparse.Namespace) -> int:
    conn = _open(args)
    try:
        network = None if args.network == "all" else args.network
        apps = analysis.top_apps(conn, network, *_window(args.days), limit=args.limit)
    finally:
        conn.close()
    if not apps:
        print("No data in this range yet. Run `mbt collect` with your phone connected.")
        return 0
    width = max(len("App"), *(len(a.label) for a in apps))
    print(f"{'App':<{width}}  {'MB':>9}  {'Background':>10}")
    for app in apps:
        share = app.background / app.total if app.total else 0
        print(f"{app.label:<{width}}  {app.total / 2**20:>9.0f}  {share:>10.0%}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from megabyte_tracker.web.server import make_server

    db_path = args.db or store.default_db_path()
    store.open_db(db_path).close()
    httpd = make_server(db_path, "127.0.0.1", args.port)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    print(f"Dashboard running at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


def cmd_estimate(args: argparse.Namespace) -> int:
    conn = _open(args)
    try:
        store.save_estimate(conn, args.month, round(args.mobile_gb * 2**30))
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    finally:
        conn.close()
    print(f"Saved an estimate of {args.mobile_gb:g} GB of mobile data for {args.month}.")
    return 0


def cmd_recap(args: argparse.Namespace) -> int:
    from megabyte_tracker.recap import build_recap

    year = args.year or datetime.now().year
    conn = _open(args)
    try:
        data = build_recap(conn, year, int(time.time()))
    finally:
        conn.close()
    gb = 2**30
    print(f"Your {year} online")
    if not data["measured_days"]:
        print("  No data for this year yet. Run `mbt collect` with your phone connected.")
    else:
        print(
            f"  Measured: {data['measured_from']} to {data['measured_to']} "
            f"({data['measured_days']} days)"
        )
        print(f"  Mobile data: {data['mobile_total'] / gb:.1f} GB")
        print(f"  Hotspot: {data['hotspot_total'] / gb:.1f} GB ({data['hotspot_share']:.0%})")
        if data["top_mobile_app"]:
            print(f"  Top app on mobile data: {data['top_mobile_app']}")
        print(f"  You are: {data['persona']}")
        if data["year_estimate"]:
            est = data["year_estimate"]
            print(f"  Whole year (estimated): {est['mobile_total'] / gb:.1f} GB mobile data")
    print(f"  Story: run `mbt serve` and open /recap.html?year={year}")
    return 0


def cmd_schedule(args: argparse.Namespace) -> int:
    import shutil
    import subprocess

    from megabyte_tracker import schedule

    unit_dir = schedule.default_unit_dir()
    try:
        if args.action == "install":
            mbt_path = shutil.which("mbt") or str(Path(sys.argv[0]).resolve())
            schedule.install(unit_dir, mbt_path, run=schedule._systemctl)
            print(
                "Automatic collection is on: the phone every 2 hours when connected,\n"
                "laptop usage every 5 minutes.\n"
                f"Using {mbt_path}. Turn it off with `mbt schedule remove`."
            )
        else:
            schedule.remove(unit_dir, run=schedule._systemctl)
            print("Automatic collection is off.")
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Could not change the schedule: {exc}", file=sys.stderr)
        return 2
    return 0


def _gb(n: int) -> str:
    return f"{n / 2**30:.1f} GB" if n >= 2**30 else f"{round(n / 2**20)} MB"


def cmd_today(args: argparse.Namespace) -> int:
    conn = _open(args)
    try:
        now = int(time.time())
        r = daily.today_report(conn, now)
        alerts = daily.check_alerts(conn, now)
    finally:
        conn.close()
    print(f"Today ({r['date']})")
    line = f"  Mobile data: {_gb(r['mobile'])}"
    if r["typical_day"]:
        line += f"  (a normal day: {_gb(r['typical_day'])})"
    print(line)
    if r["hotspot"]:
        print(f"  Hotspot sharing: {_gb(r['hotspot'])}")
    for app in r["top_apps"][:3]:
        print(f"  - {app['label']}: {_gb(app['total'])}")
    if r["bundle"]:
        b = r["bundle"]
        print(f"  Bundle: {_gb(b['remaining'])} left, {b['days_left']} days to go")
    for a in alerts:
        print(f"  ! {a.title}: {a.body}")
    if not r["mobile"] and not alerts:
        print("  Nothing yet today. Connect your phone or run `mbt collect`.")
    return 0


def cmd_bundle(args: argparse.Namespace) -> int:
    conn = _open(args)
    try:
        if args.action == "set":
            if args.size_gb is None:
                print("Give the bundle size in GB, e.g. `mbt bundle set 10`", file=sys.stderr)
                return 2
            start = args.start or datetime.now().date().isoformat()
            try:
                daily.set_bundle(conn, args.size_gb, start, args.days)
            except ValueError as exc:
                print(exc, file=sys.stderr)
                return 2
            print(f"Tracking a {args.size_gb:g} GB bundle from {start} for {args.days} days.")
            return 0
        if args.action == "clear":
            daily.clear_bundle(conn)
            print("Bundle tracking is off.")
            return 0
        b = daily.bundle_status(conn, int(time.time()))
    finally:
        conn.close()
    if b is None:
        print("No bundle set. Example: `mbt bundle set 10 --days 30`")
        return 0
    print(f"Bundle {b['starts']} → {b['ends']}: {_gb(b['used'])} used, {_gb(b['remaining'])} left")
    print(f"  {b['days_left']} days to go, about {_gb(b['per_day'])} per day")
    if b["on_track"]:
        print("  On track: it should last until the end.")
    else:
        print(f"  At this pace it runs out around {b['runs_out']}.")
    return 0


def cmd_sample(args: argparse.Namespace) -> int:
    conn = _open(args)
    try:
        now = int(time.time())
        added = laptop.sample(conn, now)
        if args.notify:
            daily.notify(daily.new_alerts(conn, now))
    finally:
        conn.close()
    if args.verbose:
        for iface, n in added.items():
            print(f"{iface}: +{_gb(n)}")
    return 0


def cmd_laptop(args: argparse.Namespace) -> int:
    conn = _open(args)
    try:
        start, end = _window(args.days)
        networks = laptop.by_network(conn, start, end)
        clients = laptop.by_client(conn, start, end)
    finally:
        conn.close()
    if not networks and not clients:
        print("No laptop data yet. `mbt schedule install` samples it every 5 minutes.")
        return 0
    print("Laptop data by network")
    for n in networks:
        flag = "  (metered: phone hotspot?)" if n["metered"] else ""
        print(f"  {n['network']}: {_gb(n['total'])}{flag}")
    if clients:
        print("Who used your laptop's hotspot")
        for c in clients:
            print(f"  {c['name']} [{c['mac']}]: {_gb(c['total'])}")
        print('  Give a device a name: mbt name <address> "Paul\'s phone"')
    return 0


def cmd_name(args: argparse.Namespace) -> int:
    conn = _open(args)
    try:
        laptop.name_device(conn, args.mac, args.name)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    finally:
        conn.close()
    print(f"{args.mac} is now called {args.name!r}.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mbt", description="Find out where every megabyte of your internet goes."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def with_db(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
        p.add_argument("--db", help="path to the database (default: ~/.local/share/...)")
        return p

    collect = with_db(sub.add_parser("collect", help="read data usage from the phone"))
    collect.add_argument("--serial", help="which phone, if several are connected")
    collect.add_argument("--quiet", action="store_true", help="no output when no phone is found")
    collect.add_argument("--save-raw", metavar="DIR", help="also keep the raw phone dumps here")
    collect.add_argument("--notify", action="store_true", help="show desktop alerts if needed")
    collect.set_defaults(func=cmd_collect)

    top = with_db(sub.add_parser("top", help="show the apps that used the most data"))
    top.add_argument("--network", choices=["mobile", "wifi", "all"], default="mobile")
    top.add_argument("--days", type=_days, default="30", help="number of days, or 'all'")
    top.add_argument("--limit", type=int, default=15)
    top.set_defaults(func=cmd_top)

    serve = with_db(sub.add_parser("serve", help="open the dashboard in your browser"))
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--no-browser", action="store_true")
    serve.set_defaults(func=cmd_serve)

    estimate = with_db(
        sub.add_parser("estimate", help="add your carrier's figure for a month (marked estimated)")
    )
    estimate.add_argument("month", help="e.g. 2026-03")
    estimate.add_argument("--mobile-gb", type=float, required=True)
    estimate.set_defaults(func=cmd_estimate)

    recap = with_db(sub.add_parser("recap", help="summary of your year online"))
    recap.add_argument("year", nargs="?", type=int)
    recap.set_defaults(func=cmd_recap)

    today = with_db(sub.add_parser("today", help="today's data use and alerts"))
    today.set_defaults(func=cmd_today)

    bundle = with_db(sub.add_parser("bundle", help="track your data bundle"))
    bundle.add_argument("action", nargs="?", choices=["show", "set", "clear"], default="show")
    bundle.add_argument("size_gb", nargs="?", type=float, help="bundle size in GB (for set)")
    bundle.add_argument("--start", help="first day, e.g. 2026-12-10 (default: today)")
    bundle.add_argument("--days", type=int, default=30, help="how many days it lasts")
    bundle.set_defaults(func=cmd_bundle)

    samp = with_db(sub.add_parser("sample", help="record laptop usage since the last sample"))
    samp.add_argument("--notify", action="store_true", help="show desktop alerts if needed")
    samp.add_argument("--verbose", action="store_true")
    samp.set_defaults(func=cmd_sample)

    lap = with_db(sub.add_parser("laptop", help="laptop data per network and hotspot users"))
    lap.add_argument("--days", type=_days, default="30", help="number of days, or 'all'")
    lap.set_defaults(func=cmd_laptop)

    name = with_db(sub.add_parser("name", help="name a device that uses your laptop's hotspot"))
    name.add_argument("mac", help="device address, as shown by `mbt laptop`")
    name.add_argument("name", help='e.g. "Paul\'s phone"')
    name.set_defaults(func=cmd_name)

    sched = sub.add_parser("schedule", help="collect automatically (phone and laptop)")
    sched.add_argument("action", choices=["install", "remove"])
    sched.set_defaults(func=cmd_schedule)

    return parser


def main(argv: list[str] | None = None) -> int:
    import sqlite3

    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (OSError, sqlite3.Error) as exc:
        print(f"mbt: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
