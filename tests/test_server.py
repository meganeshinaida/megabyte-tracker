# SPDX-License-Identifier: GPL-3.0-or-later
import json
import re
import threading
import urllib.request
from pathlib import Path

import pytest
from seed import seeded_db

from megabyte_tracker.web import server

STATIC = Path(server.__file__).parent / "static"


@pytest.fixture
def base_url(tmp_path):
    db = tmp_path / "usage.sqlite"
    seeded_db(db).close()
    httpd = server.make_server(db, "127.0.0.1", 0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def get(url):
    with urllib.request.urlopen(url, timeout=5) as resp:
        return resp.status, resp.headers.get("Content-Type", ""), resp.read()


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.5", "::", ""])
def test_server_binds_loopback_only(tmp_path, host):
    with pytest.raises(ValueError):
        server.make_server(tmp_path / "x.sqlite", host, 0)


def test_api_summary_json(base_url):
    status, ctype, body = get(base_url + "/api/summary?days=all")
    data = json.loads(body)
    assert status == 200 and ctype.startswith("application/json")
    assert {"mobile", "wifi", "hotspot", "hotspot_share", "measured_from", "measured_to"} <= set(
        data
    )
    assert data["hotspot"] == 2000 * 2**20


def test_api_top_hours_months_days(base_url):
    top = json.loads(get(base_url + "/api/top?network=mobile&days=all")[2])
    assert top[0]["label"] == "Hotspot / tethering"
    assert len(json.loads(get(base_url + "/api/hours?days=all")[2])) == 24
    assert json.loads(get(base_url + "/api/months")[2])[0]["month"] == "2026-01"
    days = json.loads(get(base_url + "/api/days?days=all")[2])
    assert days["spikes"][0]["date"] == "2026-02-05"


def test_bad_query_is_400(base_url):
    with pytest.raises(urllib.error.HTTPError) as err:
        get(base_url + "/api/top?network=bluetooth")
    assert err.value.code == 400


def test_dashboard_served(base_url):
    status, ctype, body = get(base_url + "/")
    assert status == 200 and ctype.startswith("text/html")
    assert b"app.js" in body


def test_path_traversal_blocked(base_url):
    with pytest.raises(urllib.error.HTTPError) as err:
        get(base_url + "/../../pyproject.toml")
    assert err.value.code == 404


def test_static_has_no_remote_urls():
    allowed = {"http://www.w3.org/2000/svg"}
    for path in STATIC.rglob("*"):
        if path.is_file():
            urls = set(re.findall(r"https?://[^\s\"')]+", path.read_text())) - allowed
            assert not urls, f"{path.name} references {urls}"


def test_api_recap(base_url):
    data = json.loads(get(base_url + "/api/recap?year=2026")[2])
    assert data["year"] == 2026 and data["persona"]
    with pytest.raises(urllib.error.HTTPError) as err:
        get(base_url + "/api/recap?year=abc")
    assert err.value.code == 400


def test_recap_page_served(base_url):
    status, ctype, body = get(base_url + "/recap.html")
    assert status == 200 and ctype.startswith("text/html")
    assert b"recap.js" in body


def test_foreign_host_header_rejected(base_url):
    port = base_url.rsplit(":", 1)[1]
    req = urllib.request.Request(
        base_url + "/api/top?days=all", headers={"Host": f"evil.example:{port}"}
    )
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(req, timeout=5)
    assert err.value.code == 403
    ok = urllib.request.Request(
        base_url + "/api/top?days=all", headers={"Host": f"localhost:{port}"}
    )
    assert urllib.request.urlopen(ok, timeout=5).status == 200


def test_api_today(base_url):
    data = json.loads(get(base_url + "/api/today")[2])
    assert {"date", "mobile", "typical_day", "top_apps", "bundle", "alerts"} <= set(data)


def test_api_laptop_empty(base_url):
    import json

    status, _, body = get(f"{base_url}/api/laptop?days=7")
    assert status == 200
    assert json.loads(body) == {"networks": [], "clients": []}
