# SPDX-License-Identifier: GPL-3.0-or-later
"""Command line entry point: `mbt`."""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

from megabyte_tracker import __version__, store
from megabyte_tracker.collect import collect_phone
from megabyte_tracker.phone import adb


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
    except adb.NoDevice as exc:
        if args.quiet:
            return 0
        print(exc, file=sys.stderr)
        return 2
    except adb.AdbError as exc:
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
    collect.set_defaults(func=cmd_collect)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
