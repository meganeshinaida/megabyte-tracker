# SPDX-License-Identifier: GPL-3.0-or-later
"""A tiny local HTTP server for the dashboard. Loopback only, read only."""

import json
import mimetypes
import socket
import time
from collections.abc import Callable
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from megabyte_tracker import analysis, daily, laptop, store
from megabyte_tracker.recap import build_recap

STATIC = Path(__file__).parent / "static"
LOOPBACK = {"127.0.0.1": "127.0.0.1", "localhost": "127.0.0.1", "::1": "::1"}
ALL_TIME = (0, 2**62)
DAY = 86400


class BadRequest(Exception):
    pass


def _range(query: dict[str, list[str]], default: str = "30") -> tuple[int, int]:
    days = query.get("days", [default])[0]
    if days == "all":
        return ALL_TIME
    if not days.isdigit() or int(days) == 0:
        raise BadRequest("days must be a positive number or 'all'")
    now = int(time.time())
    return now - int(days) * DAY, now + DAY


def _network(query: dict[str, list[str]]) -> str | None:
    network = query.get("network", ["mobile"])[0]
    if network not in {"mobile", "wifi", "all"}:
        raise BadRequest("network must be mobile, wifi or all")
    return None if network == "all" else network


def _iso(ts: int | None) -> str | None:
    return None if ts is None else datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def api_summary(conn, query):
    start, end = _range(query)
    data = analysis.totals(conn, start, end)
    data["hotspot_share"] = data["hotspot"] / data["mobile"] if data["mobile"] else 0
    measured = analysis.measured_range(conn)
    data["measured_from"] = _iso(measured[0]) if measured else None
    data["measured_to"] = _iso(measured[1]) if measured else None
    return data


def api_top(conn, query):
    start, end = _range(query)
    apps = analysis.top_apps(conn, _network(query), start, end)
    return [vars(a) for a in apps]


def api_hours(conn, query):
    return analysis.by_hour(conn, *_range(query))


def api_months(conn, query):
    return [
        {"month": m, "network": n, "bytes": b} for m, n, b in analysis.by_month(conn, *ALL_TIME)
    ]


def api_days(conn, query):
    start, end = _range(query)
    return {
        "top": [{"date": d, "bytes": b} for d, b in analysis.top_days(conn, start, end)],
        "spikes": [{"date": d, "bytes": b} for d, b in analysis.spikes(conn, start, end)],
    }


def api_recap(conn, query):
    year = query.get("year", [str(datetime.now().year)])[0]
    if not (year.isdigit() and len(year) == 4):
        raise BadRequest("year must look like 2026")
    return build_recap(conn, int(year), int(time.time()))


def api_today(conn, query):
    now = int(time.time())
    data = daily.today_report(conn, now)
    data["alerts"] = [vars(a) for a in daily.check_alerts(conn, now)]
    return data


def api_laptop(conn, query):
    start, end = _range(query)
    return {
        "networks": laptop.by_network(conn, start, end),
        "clients": laptop.by_client(conn, start, end),
    }


ROUTES: dict[str, Callable] = {
    "/api/laptop": api_laptop,
    "/api/today": api_today,
    "/api/recap": api_recap,
    "/api/summary": api_summary,
    "/api/top": api_top,
    "/api/hours": api_hours,
    "/api/months": api_months,
    "/api/days": api_days,
}


def _handler(db_path: Path) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "megabyte-tracker"

        def log_message(self, format, *args):  # keep the terminal quiet
            pass

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, payload) -> None:
            self._send(status, json.dumps(payload).encode(), "application/json; charset=utf-8")

        def _host_allowed(self) -> bool:
            # Blocks DNS rebinding: a web page that points its own domain at
            # 127.0.0.1 still sends its domain in the Host header.
            port = self.server.server_address[1]
            allowed = {f"{h}:{port}" for h in ("127.0.0.1", "localhost", "[::1]")}
            return self.headers.get("Host", "") in allowed

        def do_GET(self):
            if not self._host_allowed():
                self._send(HTTPStatus.FORBIDDEN, b"Forbidden", "text/plain; charset=utf-8")
                return
            url = urlparse(self.path)
            if url.path in ROUTES:
                conn = store.open_db(db_path)
                try:
                    self._json(HTTPStatus.OK, ROUTES[url.path](conn, parse_qs(url.query)))
                except BadRequest as exc:
                    self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                finally:
                    conn.close()
                return
            self._static(url.path)

        def _static(self, path: str) -> None:
            name = "dashboard.html" if path in ("", "/") else path.lstrip("/")
            target = (STATIC / name).resolve()
            if target.parent != STATIC.resolve() or not target.is_file():
                self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain; charset=utf-8")
                return
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype.endswith("javascript"):
                ctype += "; charset=utf-8"
            self._send(HTTPStatus.OK, target.read_bytes(), ctype)

    return Handler


class _Server6(ThreadingHTTPServer):
    address_family = socket.AF_INET6


def make_server(db_path: Path | str, host: str, port: int) -> ThreadingHTTPServer:
    if host not in LOOPBACK:
        raise ValueError("The dashboard only listens on this computer (127.0.0.1 or ::1).")
    bind = LOOPBACK[host]
    server_cls = _Server6 if bind == "::1" else ThreadingHTTPServer
    return server_cls((bind, port), _handler(Path(db_path)))
