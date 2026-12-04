# Security Policy

## Supported versions

The project is in early development. Security fixes are applied to the latest release on `main`.

## Reporting a vulnerability

**Please do not open a public issue for security problems.**

Report it privately through GitHub:
**Security → Report a vulnerability** on this repository
(GitHub private vulnerability reporting).

Please include:

- what the issue is and its impact,
- steps to reproduce,
- affected version / commit.

You can expect an acknowledgement within 7 days. Once fixed, the issue will be disclosed in the
changelog, with credit to you if you wish.

## Scope notes

megabyte-tracker handles personal usage data and, for hotspot tracking, a privileged setup step.
Issues of particular interest:

- any path where usage data leaves the machine,
- privilege escalation through the hotspot setup,
- the local dashboard being reachable from other devices on the network.
