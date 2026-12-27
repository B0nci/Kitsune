# Kitsune Core · Windows x64

The 3.9.5 launcher expects a readiness signal from the bundled core. Use the complete [3.9.5 installer](https://github.com/B0nci/Kitsune/releases/tag/v3.9.5) for a matched installation. The core build identifier `3.7.0-dev.3` is independent of the launcher version.

## Source revisions

- [Zapret 2 v1.0.7](https://github.com/bol-van/zapret2/tree/038c97e5819df10f8e8c22a2f1fffe57f2f7379b), Lua compatibility 6.
- [OpenResty LuaJIT 2](https://github.com/openresty/luajit2/tree/dcc9c9ee67e1a5d3d636bd7745e95ddb4a1c70bc), v2.1-20250826.

## Patch order

1. [kitsune-winws2.patch](kitsune-winws2.patch) adds fork metadata and startup logging.
2. [queue-count.patch](queue-count.patch) maintains the queue length during FIFO operations.
3. [readiness.patch](readiness.patch) emits the per-launch `KITSUNE_READY_V1` signal after Windows and Lua initialization.

The x64 CI build uses Cygwin, static LuaJIT and the upstream nfq2 Cygwin target. The compiler packages can change over time. For the shipped binary SHA-256 and license information, see [third-party notices](../THIRD_PARTY_NOTICES.md). The release assets include the patches and corresponding Cygwin and WinDivert source archives.
