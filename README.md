<div align="center">

# 📶 megabyte-tracker

**Your daily data guardian: see where every megabyte goes, and get warned before your bundle runs out.**

Per-app data usage from your Android phone, today's use against a normal day, bundle tracking,
desktop alerts when something eats your data — plus a yearly recap. 100% local. No accounts. No telemetry.

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
![Status: early development](https://img.shields.io/badge/status-early%20development-orange)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB)
![Platform: Linux + Android](https://img.shields.io/badge/platform-Linux%20%2B%20Android-success)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

</div>

---

## Why

Your phone burned through its data bundle again, and the built-in settings screen only tells
you half the story. Which app did it? Was it in the background at 3 a.m.? Was it your laptop
quietly downloading updates through your hotspot? Who else was connected?

**megabyte-tracker** answers those questions with real measurements, keeps the history so it
doesn't disappear after a few weeks, and at the end of the year turns it into a recap you can
actually enjoy reading.

## Features

- 📅 **Today, every day** — today's mobile data against a normal day, and the apps behind it.
- 📦 **Bundle tracking** — how much of your data bundle is left and the day it will run out at
  your current pace.
- 🔔 **Alerts** — a desktop notification when today is unusual, an app burns data in the
  background, your hotspot shares a lot, or your bundle won't last.
- 📱 **Phone, per app** — bytes used by every Android app, split **mobile data vs Wi-Fi**
  and **foreground vs background**, hour by hour. Read over USB or wireless debugging with `adb`.
  **No root, no app to install on the phone.**
- 🔥 **Hotspot total** — how much of your phone's data went out through tethering.
- 💻 **Laptop traffic** — how much your laptop used and **on which network**, with a clear flag
  when it was eating your phone's hotspot data.
- 👥 **Who used my connection** — when your laptop shares its connection, see usage
  **per connected device** (give them names like "Paul's phone").
- 🕵️ **Diagnosis dashboard** — top apps, background-heavy apps, unusual spikes, hourly heatmap.
- 🎁 **Yearly recap (bonus)** — a tap-through animated story of your year online, with shareable images.
  Every number is labelled **measured** or **estimated**, never mixed up.
- 🗄️ **Your own history** — everything is stored in a local SQLite database, so it outlives the
  phone's short retention window and laptop reboots.

## Privacy first

Usage data says a lot about a person. So:

- Everything stays **on your computer**. No server, no account, no cloud.
- **No telemetry, no analytics**, no third-party CDNs or fonts in the dashboard.
- The dashboard runs on `localhost` and works offline.
- You can delete your data at any time — it's one SQLite file.

## How it works

```
 ┌──────────────┐   adb (USB / Wi-Fi)   ┌───────────────────────────────────────────┐
 │ Android phone │ ────────────────────▶ │                megabyte-tracker            │
 └──────────────┘                       │                                             │
 ┌──────────────┐   interface counters  │  collectors → SQLite → analysis → dashboard │
 │    Laptop     │ ────────────────────▶ │                                  ↘ Wrapped  │
 └──────────────┘                       └───────────────────────────────────────────┘
 ┌──────────────┐   per-client counters
 │ Laptop hotspot│ ────────────────────▶   (who used how much)
 └──────────────┘
```

1. **Collect** — read the phone's network statistics (`dumpsys netstats`) and sample the laptop's
   network counters every 5 minutes (`/sys/class/net`, NetworkManager, `iw` for hotspot devices). Lightweight by design: no packet capture.
2. **Store** — append usage buckets to a local SQLite database, de-duplicated.
3. **Analyse** — top apps, background share, spikes, per-network and per-device totals.
4. **Present** — a local dashboard for diagnosis and a story-style yearly recap.

## Requirements

- Linux laptop (tested target: Ubuntu / Debian based distributions)
- Python 3.12+ and [`uv`](https://github.com/astral-sh/uv)
- `adb` — `sudo apt install adb`
- An Android phone with **Developer options → USB debugging** (or **Wireless debugging**) enabled

No Android Studio needed.

## Getting started

### 1. Install

```bash
git clone https://github.com/meganeshinaida/megabyte-tracker.git
cd megabyte-tracker
uv tool install .
```

This gives you the `mbt` command.

### 2. Connect your phone

1. On the phone: **Settings → About phone → tap "Build number" 7 times** to unlock Developer options.
2. **Settings → System → Developer options → turn on USB debugging.**
3. Plug the phone in and tap **Allow** on the *"Allow USB debugging?"* popup.
4. Check: `adb devices` should list your phone as `device`.

### 3. Use it

| Command | What it does |
|---|---|
| `mbt today` | Today's data use, top apps, bundle and alerts |
| `mbt bundle set 10 --days 30` | Track a 10 GB bundle that started today (`--start 2026-12-01`); `mbt bundle` shows what's left |
| `mbt laptop` | Laptop data per network, and who used your laptop's hotspot |
| `mbt name aa:bb:cc:dd:ee:ff "Paul's phone"` | Give a hotspot device a name |
| `mbt collect` | Reads your phone's data usage and saves it locally |
| `mbt top` | Top apps on mobile data for the last 30 days (`--network wifi`, `--days all`) |
| `mbt serve` | Opens the dashboard in your browser (`http://127.0.0.1:8765`) |
| `mbt recap 2026` | Your year in numbers; the animated story is at `/recap.html?year=2026` |
| `mbt estimate 2026-03 --mobile-gb 30` | Add your carrier's figure for a month the phone forgot (shown as **estimated**) |
| `mbt schedule install` | Phone every 2 hours when connected, laptop every 5 minutes, with desktop alerts |

Your data lives in `~/.local/share/megabyte-tracker/usage.sqlite`. Delete that file to start over.

### Reading the results

- **Hotspot sharing** is data other devices (your laptop, friends) used through your phone.
  If it's big, turn the hotspot off when idle, set a hotspot data limit, and on Ubuntu mark the
  hotspot Wi-Fi as *metered* so the laptop stops background downloads on it.
- **Background %** is data an app used while you weren't using it. High values are worth
  restricting in *App info → Mobile data → Background data*.
- **Spikes** are days far above a normal day.

## Development

```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

## Roadmap

- [x] Phone collector (`adb` + `dumpsys netstats`, app name mapping)
- [x] Local storage and history
- [x] Diagnosis dashboard
- [x] Year Wrapped story + share images
- [x] Automatic collection every 2 hours
- [x] Today view, bundle tracking and desktop alerts
- [x] Laptop collector (per network, metered / phone-hotspot detection)
- [x] Laptop hotspot: usage per connected device
- [ ] Android app (on-device version for people without a laptop)
- [ ] Optional: per-person phone hotspot usage on rooted phones

## Limitations (honest ones)

- Android keeps only a limited window of history (often weeks to a few months), so the tool can
  only measure from that point on — start collecting early.
- Android does **not** let normal apps see per-person usage of the phone's hotspot. That will only
  be possible on rooted phones. Per-person tracking fully works when the **laptop** shares.
- Linux only for now. iPhone is not supported.

## Related projects

Want to **block** an app from using data right now? These great open-source tools do that, and
megabyte-tracker does not try to replace them:
[RethinkDNS](https://github.com/celzero/rethink-app) ·
[NetGuard](https://github.com/M66B/NetGuard) ·
[TrackerControl](https://github.com/TrackerControl/tracker-control-android)

## Contributing

Contributions, ideas and bug reports are very welcome! Please read
[CONTRIBUTING.md](CONTRIBUTING.md) and our [Code of Conduct](CODE_OF_CONDUCT.md) first.
Found a security issue? See [SECURITY.md](SECURITY.md).

## License

megabyte-tracker is free software, released under the
[GNU General Public License v3.0](LICENSE). You can use, study, share and improve it;
modified versions you distribute must stay open source under the same license.
