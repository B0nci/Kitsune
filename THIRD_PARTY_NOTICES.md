# Acknowledgments and third-party components

Kitsune adapts the Windows distribution and presets from Flowseal, built around the original Zapret / Zapret 2 engine by bol-van. The application is unofficial and has no claimed endorsement.

| Component | Origin | Files / role |
| --- | --- | --- |
| Zapret 2 | https://github.com/bol-van/zapret2 | winws2.exe, original Lua libraries, payload data |
| Flowseal distribution | https://github.com/Flowseal/zapret-discord-youtube | strategy_catalog.py, original presets, configuration and bundled data |
| Base IP and domain lists | [Flowseal 2.0.0](https://github.com/Flowseal/zapret-discord-youtube/tree/2.0.0/lists) | Four normalized list matches; list-general.txt includes six domain entries added by B0nci for Deadlock |
| WinDivert | https://github.com/basil00/WinDivert | WinDivert.dll, WinDivert64.sys |
| Cygwin | https://cygwin.com/licensing.html | cygwin1.dll |
| Python packages | package upstreams | customtkinter, Pillow, psutil, pywin32, pystray, PyInstaller and transitive dependencies |
| Inno Setup | https://jrsoftware.org/ | installer build tool |

The [Kitsune license](LICENSE) covers original Kitsune code only. Third-party components retain their own licenses and copyright notices. See [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) for the status of redistribution and provenance verification.

## General lists

A comparison of all five list files in the original engine distribution against Flowseal 2.0.0 shows that `ipset-all.txt`, `ipset-exclude.txt`, `list-exclude.txt`, and `list-google.txt` match after line-ending and whitespace normalization. `list-general.txt` includes all 60 Flowseal entries plus six additional domain entries added by B0nci for Deadlock. The author confirmed the entries were their own additions.

The large upstream [V3nilla IP set](https://github.com/V3nilla/IPSets-For-Bypass-in-Russia) has the same Git blob hash as Flowseal 2.0.0's `ipset-all.txt.backup` (`070bf534ca122f9f05f1f6ae1dbd895f8c8a745a`), but that backup is not present in the Kitsune engine distribution. No direct use of V3nilla's large IP set was established. Accordingly, Flowseal is credited as the immediate source of the bundled base lists. V3nilla's repository has no explicit license in its current tree; if its data is later incorporated, confirm redistribution rights first. This comparison does not establish the origins of all other bundled data.

## Verified upstream references

The provided Windows package declares `LOCAL_VERSION=2.0.0` in its original
service.bat. Flowseal's official [2.0.0 release](https://github.com/Flowseal/zapret-discord-youtube/releases/tag/2.0.0)
identifies commit 7c8937d and the move to Zapret 2. This is a declared version,
not a verified binary match. In the upstream main branch, the
[MIT license](https://github.com/Flowseal/zapret-discord-youtube/blob/main/LICENSE.txt)
credits Copyright (c) 2016-2026 bol-van and Copyright (c) 2024-2026 Flowseal.
The exact 2.0.0 tag's `LICENSE.txt` was verified and is now retained in `FLOWSEAL_NOTICE.txt`. All six original Lua files match after CRLF-to-LF normalization. The candidate uses the official WinDivert v2.2.2-A x64 release instead of the original Flowseal DLL and driver. This establishes the Flowseal tag provenance for those files, not the original WinDivert release or the rights for every payload/list.

The original Flowseal strategy text and the adapted configuration-mode
arguments are retained in the source; their original copyright and applicable
license terms are preserved separately from the Kitsune license. See
`FLOWSEAL_NOTICE.txt` for the notice from the 2.0.0 tag.

WinDivert and Cygwin are not distributed in the external-engine-only installer.
The [Cygwin licensing terms](https://cygwin.com/licensing.html) describe LGPL-3.0
or later for its API library. WinDivert's upstream
[license](https://github.com/basil00/WinDivert/blob/master/LICENSE) describes the available license options.

The launcher-only installer still incorporates Python and third-party Python
packages. The build collects installed distribution versions and available notices
into `runtime-notices/`. This inventory includes build tools; it is not an exact
packed-file manifest. The inventory does not constitute a complete license or provenance review.

## Kitsune native fork

The Windows binary's reported upstream revision was confirmed as bol-van/zapret2 v1.0.7, commit 038c97e5819df10f8e8c22a2f1fffe57f2f7379b (Lua compatibility 6). The native source patches and exact LuaJIT source revision are documented under `native/`. The build includes upstream Zapret and LuaJIT copyright notices. Cygwin runtime/package versions and binary hashes are recorded in the native build artifact; distribution requirements and outstanding verification are documented in the release checklist. The pinned Zapret 2 and LuaJIT license texts were compared with the upstream revisions and match. `WINDIVERT_LICENSE_REFERENCE.txt` contains the official v2.2.2 license as a reference; the candidate uses the matching official signed driver and DLL, with accompanying source materials.


## v3.9.5 Final

The [release assets](https://github.com/B0nci/Kitsune/releases/tag/v3.9.5) include the corresponding-source archive for WinDivert v2.2.2 and Cygwin 3.6.12-1. The archive also includes the three [native patches](native/README.md) and their upstream notices. The ready-enabled winws2.exe SHA-256 is `c299c707dcbfba8ae3c89ccbcd7c3c0baae8ac0e7f3055219f6f0596bdc9f022`. The two WinDivert binaries and cygwin1.dll match the hashes in the historical table below.

The full installer contains the original launcher license, Flowseal notice, native and Cygwin notices and the build environment's runtime notice inventory. The Windows installation check verified the listed notice files for 15 Python distributions. These checks cover the contents and origin of the distributed files.

## v3.7.0 engine provenance

The replacement installer uses the official WinDivert v2.2.2-A x64 DLL and driver. The driver Authenticode signature was valid; the installed engine binaries matched the staged binaries. Native fork identity, 96 strategy/mode dry-runs, UI, clean install, upgrade, relocation and uninstall checks passed. The owner confirmed YouTube and Discord operation on the preceding candidate. The final package removes one owner-added domain without changing the engine binaries. Game connectivity and network behavior after this list change remain unverified.

| File | SHA-256 |
| --- | --- |
| WinDivert.dll | `c1e060ee19444a259b2162f8af0f3fe8c4428a1c6f694dce20de194ac8d7d9a2` |
| WinDivert64.sys | `8da085332782708d8767bcace5327a6ec7283c17cfb85e40b03cd2323a90ddc2` |
| cygwin1.dll | `ed9d5379061e5de79c3375cc62246c2142ea1c97d94f4d16bfbea6fb1b7fc889` |
| winws2.exe | `f95e19eb9439d04f4b7989e4e49e26c0a7fc303b32a102e09a8bb623d545e826` |

Installer and corresponding-source archive checksums are provided alongside the release assets.

Cygwin runtime version: 3.6.12-1 (x86_64). Its API library is LGPL-3.0-or-later with the [Cygwin linking exception](https://cygwin.com/licensing.html). The source package contains the full upstream newlib-cygwin source archive and Cygwin packaging recipe. Exact Cygwin notices are retained under `native/cygwin/` and copied into the installer. Corresponding [Cygwin source package listing](https://cygwin.org/cygwin/packages/summary/cygwin-src.html) and [WinDivert source](https://github.com/basil00/WinDivert/tree/v2.2.2) are available upstream. Source archive SHA-256 values: Cygwin 3.6.12-1 `a7568019f048f95a61243b0ab389357947851a33ec50d7f6e8d8542aaee00150`; WinDivert v2.2.2 `300c1b14e08652e0f8647bf06e9b212f924af76cb2459bd0f88da481c9b08336`. Python package dependencies are pinned in `requirements-release.txt`.

Of the 43 files in the original engine distribution, 42 match Flowseal 2.0.0 byte-for-byte or after line-ending normalization; the final list retains six additional domain entries added by B0nci. Redistribution review remains open.
