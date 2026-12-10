# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `mbt today`: today's mobile data against a normal day, top apps, bundle and alerts.
- `mbt bundle set|clear`: track a data bundle and see when it runs out at the current pace.
- Desktop alerts (`mbt collect --notify`, used by the timer): unusual day, background data
  hogs, heavy hotspot sharing, low bundle or a bundle that won't last. Each alert once per day.
- Dashboard "Today" card with bundle meter and alerts.
- Laptop tracking (`mbt sample`, every 5 minutes): data per network, metered networks flagged,
  and an alert when the laptop uses a lot of a phone hotspot.
- Laptop hotspot: data per connected device (`mbt laptop`), named from DHCP or with `mbt name`.
- Dashboard "Laptop" card.

### Fixed

- Friendly errors instead of tracebacks for database, file and port problems.
- adb "no permissions" state and daemon start-up lines are understood.
- Work-profile apps get their app name.
- Dashboard and recap no longer get stuck when the server returns an error.

### Changed

- megabyte-tracker is now positioned as a daily data guardian; the yearly recap is a bonus.

## [0.1.0] - 2026-12-07

### Added

- `mbt collect`: read per-app data usage from an Android phone over adb (mobile vs Wi-Fi,
  foreground vs background, hotspot), no root needed. Dual-SIM entries are summed; subscriber
  IDs and the device serial are never stored.
- Local SQLite history that keeps growing beyond the phone's retention window, without double
  counting when collecting again.
- `mbt top`: top apps in the terminal.
- `mbt serve`: local diagnosis dashboard (127.0.0.1 only) with totals, top apps, hour-of-day
  chart, biggest days and spikes, and month-by-month view.
- `mbt recap` and an animated recap story with "Save image" for sharing.
- `mbt estimate`: add carrier figures for forgotten months, always labelled as estimated.
- `mbt schedule install|remove`: automatic collection every 2 hours with a systemd user timer.
- Project README, license (GPL-3.0), contributing guide, code of conduct and security policy.
