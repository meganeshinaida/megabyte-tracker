# SPDX-License-Identifier: GPL-3.0-or-later
"""Laptop usage: bytes per network, and per device when the laptop shares a hotspot.

Linux keeps running byte counters per network interface and, for a Wi-Fi
hotspot, per connected device. `mbt sample` reads them every few minutes and
stores the difference since the last reading, credited to the network the
laptop was on. No packet capture, no root.
"""

import sqlite3
import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

SYS_NET = Path("/sys/class/net")
LEASES = Path("/var/lib/NetworkManager")
HOUR = 3600

Run = Callable[[list[str]], str]

SCHEMA = """
CREATE TABLE IF NOT EXISTS laptop_last (
    key TEXT PRIMARY KEY, rx INTEGER NOT NULL, tx INTEGER NOT NULL, at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS laptop_usage (
    hour INTEGER NOT NULL, iface TEXT NOT NULL, network TEXT NOT NULL,
    metered INTEGER NOT NULL DEFAULT 0, rx INTEGER NOT NULL, tx INTEGER NOT NULL,
    PRIMARY KEY (hour, iface, network)
);
CREATE TABLE IF NOT EXISTS hotspot_usage (
    hour INTEGER NOT NULL, mac TEXT NOT NULL, rx INTEGER NOT NULL, tx INTEGER NOT NULL,
    PRIMARY KEY (hour, mac)
);
CREATE TABLE IF NOT EXISTS client_names (
    mac TEXT PRIMARY KEY, name TEXT, hostname TEXT
);
"""


def run_cmd(argv: list[str]) -> str:
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def read_counters(sys_net: Path = SYS_NET) -> dict[str, tuple[int, int]]:
    """Byte counters of real network hardware (skips loopback, Docker, bridges, VPN)."""
    counters = {}
    for iface in sorted(sys_net.iterdir()) if sys_net.exists() else []:
        if not (iface / "device").exists():
            continue
        try:
            rx = int((iface / "statistics" / "rx_bytes").read_text())
            tx = int((iface / "statistics" / "tx_bytes").read_text())
        except (OSError, ValueError):
            continue
        counters[iface.name] = (rx, tx)
    return counters


def active_networks(run: Run) -> dict[str, tuple[str, bool]]:
    """Interface → (connection name, metered) from NetworkManager."""
    out = run(["nmcli", "-t", "-f", "DEVICE,NAME", "connection", "show", "--active"])
    networks = {}
    for line in out.splitlines():
        device, _, name = line.replace("\\:", "\0").partition(":")
        if not device or not name:
            continue
        metered = run(["nmcli", "-g", "GENERAL.METERED", "device", "show", device])
        networks[device] = (name.replace("\0", ":"), metered.strip().startswith("yes"))
    return networks


def parse_stations(text: str) -> dict[str, tuple[int, int]]:
    """`iw dev X station dump` → mac → (bytes from the device, bytes to the device)."""
    stations: dict[str, list[int]] = {}
    mac = None
    for line in text.splitlines():
        if line.startswith("Station "):
            mac = line.split()[1].lower()
            stations[mac] = [0, 0]
        elif mac and ":" in line:
            key, _, value = line.strip().partition(":")
            if key == "rx bytes":
                stations[mac][0] = int(value.strip() or 0)
            elif key == "tx bytes":
                stations[mac][1] = int(value.strip() or 0)
    return {m: (v[0], v[1]) for m, v in stations.items()}


def hotspot_interfaces(run: Run) -> list[str]:
    """Wi-Fi interfaces currently running as an access point (sharing a connection)."""
    found, iface = [], None
    for line in run(["iw", "dev"]).splitlines():
        line = line.strip()
        if line.startswith("Interface "):
            iface = line.split()[1]
        elif line == "type AP" and iface:
            found.append(iface)
    return found


def read_hostnames(leases_dir: Path = LEASES) -> dict[str, str]:
    """mac → hostname from NetworkManager's hotspot DHCP leases, if readable."""
    names = {}
    for path in leases_dir.glob("dnsmasq-*.leases") if leases_dir.exists() else []:
        try:
            lines = path.read_text().splitlines()
        except OSError:
            continue
        for line in lines:
            parts = line.split()
            if len(parts) >= 4 and parts[3] != "*":
                names[parts[1].lower()] = parts[3]
    return names


def _delta(conn: sqlite3.Connection, key: str, rx: int, tx: int, now: int) -> tuple[int, int]:
    row = conn.execute("SELECT rx, tx FROM laptop_last WHERE key = ?", (key,)).fetchone()
    conn.execute(
        "INSERT INTO laptop_last (key, rx, tx, at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT (key) DO UPDATE SET rx = excluded.rx, tx = excluded.tx, at = excluded.at",
        (key, rx, tx, now),
    )
    if row is None:
        return 0, 0  # first reading: nothing to compare with yet
    # A counter that went down was reset (reboot, reconnect): count from zero.
    return (rx - row[0] if rx >= row[0] else rx), (tx - row[1] if tx >= row[1] else tx)


def sample(
    conn: sqlite3.Connection,
    now: int,
    run: Run = run_cmd,
    sys_net: Path = SYS_NET,
    leases_dir: Path = LEASES,
) -> dict[str, int]:
    """Read counters once and store what changed. Returns bytes added per interface."""
    conn.executescript(SCHEMA)
    hour = now - now % HOUR
    networks = active_networks(run)
    added = {}
    with conn:
        for iface, (rx, tx) in read_counters(sys_net).items():
            drx, dtx = _delta(conn, f"if:{iface}", rx, tx, now)
            if not drx and not dtx:
                continue
            name, metered = networks.get(iface, ("Not connected", False))
            conn.execute(
                "INSERT INTO laptop_usage (hour, iface, network, metered, rx, tx) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (hour, iface, network) DO UPDATE SET "
                "rx = rx + excluded.rx, tx = tx + excluded.tx, metered = excluded.metered",
                (hour, iface, name, int(metered), drx, dtx),
            )
            added[iface] = drx + dtx
        hostnames = read_hostnames(leases_dir)
        for ap in hotspot_interfaces(run):
            for mac, (rx, tx) in parse_stations(run(["iw", "dev", ap, "station", "dump"])).items():
                drx, dtx = _delta(conn, f"sta:{mac}", rx, tx, now)
                if mac in hostnames:
                    conn.execute(
                        "INSERT INTO client_names (mac, hostname) VALUES (?, ?) "
                        "ON CONFLICT (mac) DO UPDATE SET hostname = excluded.hostname",
                        (mac, hostnames[mac]),
                    )
                if drx or dtx:
                    conn.execute(
                        "INSERT INTO hotspot_usage (hour, mac, rx, tx) VALUES (?, ?, ?, ?) "
                        "ON CONFLICT (hour, mac) DO UPDATE SET "
                        "rx = rx + excluded.rx, tx = tx + excluded.tx",
                        (hour, mac, drx, dtx),
                    )
    return added


def name_device(conn: sqlite3.Connection, mac: str, name: str) -> None:
    mac = mac.strip().lower()
    if len(mac.split(":")) != 6:
        raise ValueError(f"That doesn't look like a device address (aa:bb:cc:dd:ee:ff): {mac!r}")
    conn.executescript(SCHEMA)
    with conn:
        conn.execute(
            "INSERT INTO client_names (mac, name) VALUES (?, ?) "
            "ON CONFLICT (mac) DO UPDATE SET name = excluded.name",
            (mac, name.strip()),
        )


def by_network(conn: sqlite3.Connection, start: int, end: int) -> list[dict]:
    conn.executescript(SCHEMA)
    rows = conn.execute(
        "SELECT network, MAX(metered), SUM(rx), SUM(tx) FROM laptop_usage "
        "WHERE hour >= ? AND hour < ? GROUP BY network ORDER BY SUM(rx + tx) DESC",
        (start, end),
    )
    return [
        {"network": n, "metered": bool(m), "download": rx, "upload": tx, "total": rx + tx}
        for n, m, rx, tx in rows
    ]


def by_client(conn: sqlite3.Connection, start: int, end: int) -> list[dict]:
    """Who used the laptop's hotspot. 'download' is what the device received."""
    conn.executescript(SCHEMA)
    rows = conn.execute(
        "SELECT h.mac, c.name, c.hostname, SUM(h.rx), SUM(h.tx) FROM hotspot_usage h "
        "LEFT JOIN client_names c ON c.mac = h.mac WHERE h.hour >= ? AND h.hour < ? "
        "GROUP BY h.mac ORDER BY SUM(h.rx + h.tx) DESC",
        (start, end),
    )
    return [
        {
            "mac": mac,
            "name": name or hostname or f"Device {mac[-5:]}",
            "download": tx,
            "upload": rx,
            "total": rx + tx,
        }
        for mac, name, hostname, rx, tx in rows
    ]


def metered_today(conn: sqlite3.Connection, now: int) -> int:
    """Bytes the laptop used today on metered networks (such as a phone hotspot)."""
    conn.executescript(SCHEMA)
    midnight = int(datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0).timestamp())
    (total,) = conn.execute(
        "SELECT COALESCE(SUM(rx + tx), 0) FROM laptop_usage WHERE metered = 1 AND hour >= ?",
        (midnight - midnight % HOUR,),
    ).fetchone()
    return total
