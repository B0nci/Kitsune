# Kitsune 3.7 — development notes

This source-only release candidate contains the launcher and native fork patches; the engine bundle is excluded. See RELEASE_CHECKLIST.md for current verification and publication gates.

## First implementation

- Extended Diagnostics dialog without changing the existing main window.
- Per-service saved strategy selection for YouTube, Discord and Steam (not concurrent per-app routing).
- Opt-in HTTPS response timing and sequential testing of up to five available strategies. A successful response does not imply video playback, voice or gameplay.
- Opt-in bounded restart after an unexpected stop of an active owned process, at most two attempts in two minutes; no restarting an external process.
- Failure explanations and engine RSS/status display; current history, notifications and conflict checks retained.
- Explicit JSON backup/restore for known configuration files only.
- Local ZIP engine update with independently supplied SHA-256, safe extraction, preflight, preservation of user configuration, and directory rollback for the owned engine only. A single previous version is retained; subsequent update requires manual review/removal of the previous backup.

## Release gates

See RELEASE_CHECKLIST.md for the current candidate validation and outstanding publication requirements. The online update catalogue and longer service checks are possible future improvements; the current local ZIP update requires an independently obtained trusted checksum.

## Passive game connection diagnostics

- Extended Diagnostics → Game process diagnostics: select a running process by name/PID, start observation manually, then reproduce the connection issue in-game.
- Read-only socket table snapshots every two seconds, at most 30 minutes. Last 400 changes (TCP remote IP/port and observed state; UDP local ports only). Stop on request, process exit, access error or window close.
- Export a local text report explicitly; no packet capture, payload inspection, network probes, engine changes or uploads. Reports contain observed TCP remote addresses; inspect them before sharing.
- Windows UDP socket tables do not expose remote endpoints. Short-lived connections can be missed; snapshots cannot measure packet loss, infer timeout causes, or establish that a server is blocked. Game-server UDP capture requires a separately validated implementation.
