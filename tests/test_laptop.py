# SPDX-License-Identifier: GPL-3.0-or-later
from datetime import datetime

from megabyte_tracker import laptop, store

STATION_DUMP = """Station 3c:aa:bb:cc:dd:01 (on wlp2s0)
\tinactive time:\t120 ms
\trx bytes:\t1000
\ttx bytes:\t5000
Station 3c:aa:bb:cc:dd:02 (on wlp2s0)
\trx bytes:\t10
\ttx bytes:\t20
"""


def make_iface(root, name, rx, tx, hardware=True):
    d = root / name
    (d / "statistics").mkdir(parents=True, exist_ok=True)
    (d / "statistics" / "rx_bytes").write_text(f"{rx}\n")
    (d / "statistics" / "tx_bytes").write_text(f"{tx}\n")
    if hardware:
        (d / "device").mkdir(exist_ok=True)


def fake_run(network="Meggy", metered=True, ap=False, stations=STATION_DUMP):
    def run(argv):
        if argv[:2] == ["nmcli", "-t"]:
            return f"wlp2s0:{network}\n"
        if argv[:2] == ["nmcli", "-g"]:
            return "yes (guessed)\n" if metered else "no\n"
        if argv == ["iw", "dev"]:
            return f"phy#0\n\tInterface wlp2s0\n\t\ttype {'AP' if ap else 'managed'}\n"
        if argv[:2] == ["iw", "dev"] and argv[-1] == "dump":
            return stations
        return ""

    return run


def test_read_counters_skips_virtual_interfaces(tmp_path):
    make_iface(tmp_path, "wlp2s0", 10, 20)
    make_iface(tmp_path, "docker0", 99, 99, hardware=False)
    assert laptop.read_counters(tmp_path) == {"wlp2s0": (10, 20)}


def test_parse_stations():
    assert laptop.parse_stations(STATION_DUMP) == {
        "3c:aa:bb:cc:dd:01": (1000, 5000),
        "3c:aa:bb:cc:dd:02": (10, 20),
    }


def test_active_networks_unescapes_names():
    def run(argv):
        return "wlp2s0:Cafe\\: guest\n" if argv[1] == "-t" else "no\n"

    assert laptop.active_networks(run) == {"wlp2s0": ("Cafe: guest", False)}


def test_sample_counts_differences_per_network(tmp_path):
    conn = store.open_db(tmp_path / "db.sqlite")
    net = tmp_path / "net"
    now = int(datetime(2026, 12, 10, 14, 5).timestamp())
    make_iface(net, "wlp2s0", 1000, 500)
    assert laptop.sample(conn, now, fake_run(), net, tmp_path) == {}  # first reading
    make_iface(net, "wlp2s0", 4000, 1500)
    assert laptop.sample(conn, now + 300, fake_run(), net, tmp_path) == {"wlp2s0": 4000}
    make_iface(net, "wlp2s0", 100, 0)  # rebooted: counter reset
    laptop.sample(conn, now + 600, fake_run(network="Home", metered=False), net, tmp_path)
    nets = laptop.by_network(conn, 0, 2**40)
    assert nets == [
        {"network": "Meggy", "metered": True, "download": 3000, "upload": 1000, "total": 4000},
        {"network": "Home", "metered": False, "download": 100, "upload": 0, "total": 100},
    ]
    assert laptop.metered_today(conn, now + 600) == 4000


def test_hotspot_clients_named_from_leases_and_user(tmp_path):
    conn = store.open_db(tmp_path / "db.sqlite")
    (tmp_path / "dnsmasq-wlp2s0.leases").write_text(
        "1765400000 3c:aa:bb:cc:dd:01 10.42.0.12 pauls-phone *\n"
    )
    net = tmp_path / "net"
    make_iface(net, "wlp2s0", 0, 0)
    run1 = fake_run(ap=True, stations=STATION_DUMP)
    laptop.sample(conn, 1_765_400_000, run1, net, tmp_path)
    bigger = STATION_DUMP.replace("5000", "905000").replace("\t20", "\t2020")
    laptop.sample(conn, 1_765_400_300, fake_run(ap=True, stations=bigger), net, tmp_path)
    clients = laptop.by_client(conn, 0, 2**40)
    assert [(c["name"], c["download"]) for c in clients] == [
        ("pauls-phone", 900000),
        ("Device dd:02", 2000),
    ]
    laptop.name_device(conn, "3C:AA:BB:CC:DD:02", "Paul's laptop")
    assert laptop.by_client(conn, 0, 2**40)[1]["name"] == "Paul's laptop"


def test_name_device_rejects_bad_address(tmp_path):
    conn = store.open_db(tmp_path / "db.sqlite")
    try:
        laptop.name_device(conn, "paul", "x")
    except ValueError as exc:
        assert "address" in str(exc)
    else:
        raise AssertionError("expected ValueError")
