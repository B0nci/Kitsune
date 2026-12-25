# Release gate — Kitsune v3.8.0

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
