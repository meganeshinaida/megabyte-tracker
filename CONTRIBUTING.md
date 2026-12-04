# Contributing to megabyte-tracker

Thanks for your interest! Every contribution helps — code, bug reports, ideas, docs, or testing
on a phone model we don't have.

## Ways to help

- **Report a bug** — open an issue using the *Bug report* template.
- **Suggest a feature** — open an issue using the *Feature request* template.
- **Share a phone sample** — `dumpsys netstats` output differs between Android versions and
  manufacturers. Anonymised samples help us support more phones.
  **Never post raw output publicly** without removing personal information (account names,
  IMSI/subscriber IDs, Wi-Fi network names).
- **Send a pull request** — see below.

## Development workflow

1. Fork the repository and create a branch from `main`:
   `git checkout -b feat/short-description`
2. Make your change, with tests where it makes sense.
3. Make sure lint and tests pass locally.
4. Write commit messages in the [Conventional Commits](https://www.conventionalcommits.org/)
   style, e.g. `feat: parse tethering stats` or `fix: handle counter reset after reboot`.
5. Update `CHANGELOG.md` under **Unreleased** if your change is user-visible.
6. Open a pull request and fill in the template.

## Ground rules

- **Privacy is a feature.** No telemetry, no network calls to third parties, no remote assets
  in the dashboard. PRs that send user data anywhere will not be merged.
- **Keep it light.** Collectors run in the background on people's laptops — avoid heavy
  polling or packet capture.
- **Measured vs estimated.** Any estimated number must be labelled as such in data and UI.
- **No real personal data in the repo.** Test fixtures must be synthetic or anonymised.

## License of contributions

By contributing, you agree that your contributions are licensed under the
[GPL-3.0](LICENSE), the same license as the project.

## Code of Conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md). By participating,
you are expected to uphold it.
