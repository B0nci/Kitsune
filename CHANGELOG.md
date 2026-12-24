# Changelog

## 3.7.0 (private release)
- Add experimental service profiles, HTTPS probes, bounded automatic strategy testing and recovery.
- Add extended diagnostics, engine memory monitoring, configuration backup and restore.
- Add local hash-verified engine ZIP update and rollback (owned engine only).
- Restore the installation directory page, preserve the previous path on upgrade, and require uninstall before changing the installation directory.
- Include native Kitsune winws2 fork, passive game socket diagnostics and direct EXE distribution via GitHub Releases.
- Public redistribution remains pending; HTTPS diagnostics do not prove gameplay or bypass effectiveness.

## 3.6.2
- Restore omitted YouTube WS Lua initialization and original global options.
- Add regression coverage for all WS modes and strategy templates.

## 3.6.1 (private release candidate)
- Credit original Zapret author and Flowseal distribution in documentation and Settings > About.
- Add repository documentation, release review checklist, ignore rules and automated core tests.
- Add MIT for original code and retain the upstream attribution.
- Support launcher-only installer without redistributing the separate engine; SHA-256 generated after successful build.
- No changes to the existing process control logic or strategy commands.

## 3.6
- Native configuration preparation, preflight checks, external conflict detection and crash diagnostics.
- Version source, build cache and offline build option.

### Private clean-install preview
- Optional launcher-only installation, even when no engine is present.
- Connect a trusted existing engine later from Settings; validate files before enabling strategies.

### Private bundled preview
- Full setup installs its own engine beside Kitsune, skips external-engine choice and never scans other drives.
- Private test artifact only; redistribution review is pending.
