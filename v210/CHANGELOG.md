# SonicWallTool v2.1.0

## What's New
- **Optional TOTP Support for Users & Groups:** Added an optional `TOTP` column (`Yes`/`Y` or `No`/`N`) to `UserTemplate.xlsx` and `UserGroupTemplate.xlsx`. When enabled, `one-time-password totp` is applied strictly to local users in the User generator and strictly to user groups in the User Group generator.
- **Smart IPv6 / IPv4 Address Group Classification:** Address groups containing MAC, FQDN, or IPv6 objects are automatically generated as `address-group ipv6`, while IPv4-only groups remain `address-group ipv4`.
- **Live Date, Time & Timezone Badge:** Added a real-time clock with local timezone and UTC offset display in the top-right corner of the main window.
- **In-App Log Search (`Ctrl+F` / `Cmd+F`):** Added live keyword highlighting with `Next` / `Previous` navigation and match counters across all generator tabs.
- **Seamless Windows Installer & Silent Auto-Updates:** Replaced `SonicUpdater.exe` with built-in GitHub Release update checking (`Help -> Check for Updates`). `SonicInstaller.exe` detects running instances, uninstalls previous versions cleanly before upgrading, preserves your installation directory, and blocks update checks while batch generation is active.

## Architecture & Performance Improvements
- Refactored the codebase into the modular `sonicwall_tool` package (`core`, `ui`, `utils`, `workers`).
- Added parallel batch processing with `Stop` support and automatic removal of completed files when interrupted.
- Added persistent window size and position memory (`%APPDATA%\SonicWallTool\window_settings.json`).

## Downloads
- **`SonicInstaller.exe`** — Recommended Windows installer (supports both fresh installations and clean upgrades from `v2.0.1`).
- **`SonicWallTool_v210.exe`** — Standalone portable executable (also used automatically by the `v2.0.1` in-app updater).
