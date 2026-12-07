# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
