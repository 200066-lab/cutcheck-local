# Changelog

## 0.2.1

- Windows setup validates a real Python interpreter and supports CUTCHECK_PYTHON; skips the Microsoft Store alias.
- Fresh install and dependency checks; version check for the Windows launcher.
- Improve resistance to minor codec fluctuations in freeze detection.
- Distinguish same-named videos in batch reports and explicitly report whether audio was checked.
- CI tests install the distribution and validate the example, including Windows launch scripts. macOS runs both Python versions serially on one runner; version tags no longer trigger duplicate CI runs.
- Reproducible local Windows portable build.

## 0.2.0

- Bilingual desktop GUI for selecting videos/folders and scanning without command-line arguments.
- Timestamped output folders, progress log, cancellation and local report launcher.
- Added tests around launch argument safety and non-overwriting output paths.
- Windows setup and launch scripts for a local virtual environment.

## 0.1.0

- Initial offline QC CLI.
- Black, freeze, flash, silence, informational cut detectors.
- JSON/CSV/HTML reports with candidate thumbnails.
- Synthetic tests and cross-platform CI configuration.
