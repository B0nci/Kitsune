# Engine compatibility

The public source tree contains the launcher and [native patch set](../native/README.md). The full [Kitsune 3.9.5 installer](https://github.com/B0nci/Kitsune/releases/tag/v3.9.5) includes a matching Windows engine.

A source build with `Build_Kitsune.cmd --external-engine` requires a separately supplied engine directory. Select it in Settings. The launcher waits for the `KITSUNE_READY_V1` startup signal introduced in the readiness patch. Older engines without this protocol will time out.

Keep installed binaries, runtime lists, personal configuration and logs outside the source repository.
