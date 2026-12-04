<div align="center">

# 📶 megabyte-tracker

**Find out where every megabyte of your internet goes — and get a yearly recap of it.**

Per-app data usage from your Android phone, your laptop's traffic, who used your hotspot,
and a *Wrapped*-style story of your year online. 100% local. No accounts. No telemetry.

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

> 🚧 The project is in early development. The list below is the plan for the first release;
> see the [roadmap](#roadmap) for progress.

- 📱 **Phone, per app** — bytes used by every Android app, split **mobile data vs Wi-Fi**
  and **foreground vs background**, hour by hour. Read over USB or wireless debugging with `adb`.
  **No root, no app to install on the phone.**
- 🔥 **Hotspot total** — how much of your phone's data went out through tethering.
- 💻 **Laptop traffic** — how much your laptop used and **on which network**, with a clear flag
  when it was eating your phone's hotspot data.
- 👥 **Who used my connection** — when your laptop shares its connection, see usage
  **per connected device** (give them names like "Paul's phone").
- 🕵️ **Diagnosis dashboard** — top apps, background-heavy apps, unusual spikes, hourly heatmap.
- 🎁 **Year Wrapped** — a tap-through animated story of your year online, with shareable images.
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
   network counters a few times an hour. Lightweight by design: no packet capture.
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

> Installation instructions will land with the first release. Watch or star the repo to follow along.

## Roadmap

- [ ] Phone collector (`adb` + `dumpsys netstats`, app name mapping)
- [ ] Local storage and history
- [ ] Laptop collector (per network, hotspot-tethering detection)
- [ ] Diagnosis dashboard
- [ ] Laptop hotspot: usage per connected device
- [ ] Year Wrapped story + share images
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
