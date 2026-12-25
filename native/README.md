# Kitsune native winws2 — patched upstream core

The existing binary declared `github version v1.0.7 (038c97e5819df10f8e8c22a2f1fffe57f2f7379b) lua_compat_ver 6` when run on Windows. The source overlay is pinned to that original upstream commit (bol-van/zapret2), and LuaJIT to openresty/luajit2 commit dcc9c9ee67e1a5d3d636bd7745e95ddb4a1c70bc, the upstream v2.1-20250826 release.

The first native patch adds `--kitsune-info` (machine-readable fork identity before service or packet capture initialization) and flushing of the original startup banner for crash diagnostics. A second patch replaces repeated linear queue counts with a constant-time count, retaining the existing FIFO behavior and capacity. The isolated test checks queue invariants and struct size. It intentionally does not change traffic strategy behavior or claim improved bypass or reduced process RAM. The upstream MIT license remains in `UPSTREAM_LICENSE.txt`.

The validation workflow checked out both exact sources, applies the patch, builds x64 using signed Cygwin packages, records the actual compiler/package versions and binary SHA-256, and validates all 96 strategy/mode combinations without packet capture. The Cygwin package mirror is current rather than snapshot-pinned, so the recipe is source-pinned, not yet guaranteed byte-for-byte reproducible.

The source-only export contains the patches and upstream license notices, not the compiled candidate. The original validation artifacts are not included. The corresponding third-party source archive and licenses accompany the v3.8.0 release. The current Cygwin runtime supplied with the native candidate must be tested together with the executable, not mixed silently with the existing older runtime.

The build workflow and its engine fixture are deliberately omitted from this source export. The source-pinned patches are retained for independent review. Installer smoke tests do not verify on-network behavior.

The Kitsune 3.8.0 release uses the same verified native core and matching Cygwin runtime as v3.7.0. Launcher changes do not modify packet processing.
