# Kitsune 3.9.5 Final · pre-release

- [x] Windows source checks passed with 47 unit tests and 32 regression scenarios.
- [x] Native identity and 96 strategy/mode dry runs passed without packet capture.
- [x] Windows installer checks covered clean installation, upgrades from 3.7.0 and 3.9.0, settings and list retention, locked driver handling and uninstallation.
- [x] A separate Windows run upgraded the 3.9.3 test installer to the exact 3.9.5 candidate and verified the four installed engine binary hashes and the presence of packaged license notices.
- [x] The installed launcher opened Strategies, Diagnostics and Settings twice per session across six starts with animations enabled or disabled.
- [x] Two local ZIP updates, archive selection, cancellation, directory replacement and rollback were exercised with test fixtures. Windows Shell cleanup used a disposable folder.
- [x] The setup and third-party source archive match their published SHA-256 files. The archive includes the matching Cygwin and WinDivert sources, notices and three native patches.
- [ ] Complete an end-to-end archive cleanup and rollback with the installed application and a live engine.
- [ ] Collect compatibility feedback across Windows versions, display scales, networks and sleep/resume cycles.

The public 3.9.0 release remains the stable fallback. The installer and third-party source archive are listed under [3.9.5 assets](https://github.com/B0nci/Kitsune/releases/tag/v3.9.5).

## Historical v3.8.0

- [x] Windows source checks, 96 native strategy/mode dry-runs, UI smoke, dialog icons, optional animation and restart/rollback simulation passed.
- [x] Clean installation, exact published v3.7.0 upgrade, identical locked driver retention, changed locked driver rejection, configuration/user-list persistence and uninstall passed.
- [x] Official WinDivert driver signature and pinned native runtime hashes verified.
- [x] Full setup and corresponding third-party source archive SHA-256 verified.
- [x] Public source tree excludes the private engine fixture and machine-specific state.
- [x] Owner confirmed the preceding RC5 in normal use and approved release of 3.8.0 after the final UI correction.
- [ ] Independent network and application compatibility testing across providers and game servers.

The native core and bundled engine data have not changed relative to the verified v3.7 distribution. The release includes the existing upstream license notices and corresponding source archive.

## Historical v3.7.0

- [x] Windows native fork identity, 96 strategy/mode dry-runs, UI and installer smoke tests passed for the replacement candidate.
- [x] Installation path selection, upgrade, relocation and uninstall tested automatically.
- [x] Official WinDivert v2.2.2-A DLL and driver staged; driver signature valid.
- [x] Installer and corresponding third-party source archive SHA-256 recorded.
- [x] Original launcher MIT license, Flowseal 2.0.0 notice, pinned Zapret 2 and LuaJIT licenses checked.
- [x] Cygwin runtime version, corresponding source archive and license notices recorded.
- [x] Source-only tree excludes engine fixture and machine-generated state.
- [x] Owner confirmed YouTube and Discord operation on the preceding candidate; game connectivity unverified.
- [ ] Review redistribution rights and notices for all packed dependencies, runtime data and artwork.
- [x] Owner confirmed the origin of the six retained additional domain entries and authorized public distribution.

The final package removes one owner-added domain; the engine binaries are unchanged. Network behavior after this list change remains unverified.
