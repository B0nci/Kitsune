# Changelog

## 3.9.5 Final (pre-release)
- Let users select and confirm one archived engine directory for cleanup in advanced diagnostics.
- Require a successful start of the current bundled engine, verify current and rollback copies before cleanup and reject linked or replaced archives.

## 3.9.4 (development milestone)
- Limit diagnostic event history and encode full report sections separately to reduce peak memory.
- Record time to first visible window, idle CPU and working set on the Windows runner.

## 3.9.3 (development milestone)
- Require a per-launch readiness signal and handle interrupted starts, shutdown and monitor errors.
- Bound engine logs, keep manual HTTPS checks and remove automatic strategy ranking.
- Unify window captions and fade timing, and test navigation in the installed application.

## 3.9.2 (development milestone)
- Save diagnostic reports on a worker thread and prevent overlapping exports.
- Separate process state from timestamped HTTPS results and reject stale responses.
- Fit settings and diagnostics to the working area with vertical scrolling.

## 3.9.1 (development milestone)
- Verify the checksums of pinned build inputs.
- Allow consecutive engine updates, refresh repaired installations and cancel queued launches.
- Keep the last working address list through early startup failures and retries.
- Restore missing settings explicitly, handle legacy encodings and roll back partial configuration writes.
- Clear service profiles and history when requested during interactive uninstall.

## 3.9.0
- Manage the owned engine with a Windows Job Object. Wait briefly between strategies and retry an early DLL initialization failure once.
- Verify installed engine files against SHA-256 baselines, including before restoring a backup when a baseline is available.
- Export launcher and engine logs, rotations, and state history into one UTF-8 report. Mask Windows profile paths and reduce repetitive list messages.
- Export a separate report containing state and launch times without raw logs, strategy names or error messages.
- Use default preferences at first launch without logging a traceback.

## 3.8.0
- Add persistent user address lists for all strategies or individual strategies: domains, HTTP(S) URLs, IPv4/IPv6 and CIDR.
- Validate and deduplicate addresses; search, edit, import/export TXT, and include lists in backup and restore.
- Search connected engine lists without modifying them, including IP subnet coverage and exclusions; warn before saving duplicate or overlapping addresses (cancel by default).
- Add a read-only address browser with per-source filtering, cancellable background queries and 300-row pages.
- Keep the main README in Russian.
- Retain the Kitsune title-bar icon in all application dialogs after CustomTkinter initialization.
- Show only the application name and version in the main window title.
- Make optional dialog-opening animations visible with a 250 ms opacity transition after mapping.
- Restart the active strategy when its effective lists change; restore the previous list and attempt recovery once on startup failure. Manual stop cancels recovery.
- Keep bundled and external lists unchanged; preserve local addresses during upgrades and silent uninstall.
- Preserve SHA-256-identical native engine binaries during upgrade; reject inaccessible or locked different binaries before installation without stopping external WinDivert services.
- Rename the application entry point to `kitsune_app.py`; version metadata remains in `app_version.py`.
- Add a CI upgrade test using the exact published 3.7 installer and simulated engine restart/rollback coverage.
- Owner confirmed the preceding RC5 in normal use; the final build passed automated Windows validation. Network behavior still depends on conditions.

## 3.7.0
- Add experimental service profiles, HTTPS probes, bounded automatic strategy testing and recovery.
- Add extended diagnostics, engine memory monitoring, configuration backup and restore.
- Add local hash-verified engine ZIP update and rollback (owned engine only).
- Restore the installation directory page, preserve the previous path on upgrade, and require uninstall before changing the installation directory.
- Include native Kitsune winws2 fork, passive game socket diagnostics and direct EXE distribution via GitHub Releases.
- HTTPS diagnostics do not prove gameplay or bypass effectiveness.

## 3.6.2
- Restore omitted YouTube WS Lua initialization and original global options.
- Add regression coverage for all WS modes and strategy templates.

## 3.6.1 (release candidate)
- Credit original Zapret author and Flowseal distribution in documentation and Settings > About.
- Add repository documentation, release review checklist, ignore rules and automated core tests.
- Add MIT for original code and retain the upstream attribution.
- Support launcher-only installer without redistributing the separate engine; SHA-256 generated after successful build.
- No changes to the existing process control logic or strategy commands.

## 3.6
- Native configuration preparation, preflight checks, external conflict detection and crash diagnostics.
- Version source, build cache and offline build option.

### Clean-install preview
- Optional launcher-only installation, even when no engine is present.
- Connect a trusted existing engine later from Settings; validate files before enabling strategies.

### Bundled preview
- Full setup installs its own engine beside Kitsune, skips external-engine choice and never scans other drives.
- Test artifact only.
