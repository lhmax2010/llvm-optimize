# 207 · Base-Dev PGO+BOLT 重跑快照

**推荐沿用 `tizen-base-dev_20261127.025007`，重跑时在同一次 QB 中加入含 364303 修复的 patchelf 源码提交。** Base-Dev 的公开快照中没有同时满足 LLVM 基线和 patchelf 修复要求的版本。原快照 manifest 包含 `platform/upstream/patchelf`，允许用对应源码覆盖该包。Toolchain QB 1252644 已用同一 LLVM 候选和 patchelf `3839c407bf2f72fe61d999508515838160235197` 通过三架构构建，两个 ARM 加速包都实际安装了 `patchelf-0.16.1-2.2`。 [Base-Dev 快照 manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007/builddata/manifest/tizen-base-dev_20261127.025007_standard.xml) · [205 的实测记录](205_qb_audit.md)

## 公开快照与构建产物

2026-12-08 核对时，公开 `snapshots` 目录没有 2026-12-01 之后的 Base-Dev 快照。其 `latest` 的 manifest 文件名仍为 `tizen-base-dev_20261127.025007_standard.xml`。公开 RBS 目录另列出两个 12 月产物。两份产物在 `snapshots` 下的同名 URL 均返回 HTTP 404，其 RBS 目录含 NGBS 分卷。 [快照目录](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/) · [latest 的 manifest 目录](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/latest/builddata/manifest/) · [RBS 目录](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/)

| 快照或 RBS 产物 | manifest 中的 LLVM | ARM 两套加速包实际安装的 patchelf | 是否满足 |
|---|---|---|---|
| 公开快照 `tizen-base-dev_20261127.025007` | `de305f2c4de2721c7aeb5a677cd0ee32c3be505c`，即 361624 PS7，早于基线 `d690b3a1` | aarch64 / armv7l 均为 `0.16.1-1.12` | 否 |
| RBS `tizen-base-dev_20261203.075442` | `908cf5891ea0e9edea7bc95334404e06ba5963fb`，本地没有该对象，未核实其基线祖先 | aarch64 / armv7l 均为 `0.16.1-1.12` | 否 |
| RBS `tizen-base-dev_20261208.165429`，即 QB 1252647 | `5ad2a9f7b61f5471d19090751fe764d7b1b513a9`，本地 Git 确认包含 `d690b3a182db27ea100b574c5b31c352ffc90aef` 和 PS7 | aarch64 / armv7l 均为 `0.16.1-1.13` | 否 |

三份 manifest 的第 133 行均挂载 `platform/upstream/patchelf`，源码均为修复前的 `c3c65fdd0e57a845cdef3b0c6dc74c5288130aa4`。LLVM 在第 113 行，`platform/upstream/qemu-accel` 在第 209 行。两套 ARM 加速包由 x86_64 worker 构建，每份日志第 158 行列出所选版本，第 350 行确认安装。原快照自身的加速包用 `0.16.1-1.12`。205 中的 `0.16.1-1.13` 来自用该输入快照重新构建的 1252647。 [11 月 27 日 aarch64 日志](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt) · [11 月 27 日 armv7l 日志](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt)

- 12 月 3 日证据。 [manifest](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261203.075442/builddata/manifest/tizen-base-dev_20261203.075442_standard.xml) · [aarch64 加速包日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261203.075442/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt) · [armv7l 加速包日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261203.075442/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt)
- 12 月 8 日证据。 [manifest](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261208.165429/builddata/manifest/tizen-base-dev_20261208.165429_standard.xml) · [aarch64 加速包日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261208.165429/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt) · [armv7l 加速包日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261208.165429/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt)

## x86_64 LLVM 构建根的实装版本

前两列是产出对应版本的历史 `llvm.spec` worker 日志中的实装包。第三列是以 `20261127.025007` 为输入的 QB 1252647。它与 D profile 生成期间留存的 G4-D 构建根在下列包的 version-release 上逐项一致。12 月 8 日 RBS 产物作为未来构建输入时会装什么版本，超出这些日志的观察范围。 [原快照 LLVM 日志，第 65–324 行](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt) · [12 月 3 日 LLVM 日志，第 65–324 行](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261203.075442/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt) · [1252647 LLVM 日志，第 67–326 行](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261208.165429/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt)

| 包 | 11 月 27 日原快照产出时 | 12 月 3 日 RBS 产出时 | 1252647 与 G4-D |
|---|---|---|---|
| clang、llvm、libllvm | `22.1.8-1.11` | `22.1.8-1.11` | `22.1.8-2.1` |
| gcc、gcc-c++、libgcc | `14.2.0-1.13` | `14.2.0-1.13` | `14.2.0-1.14` |
| binutils、binutils-libs、binutils-devel | `2.43-1.13` | `2.43-1.13` | `2.43-1.14` |
| lld | 随 llvm `22.1.8-1.11` | 随 llvm `22.1.8-1.11` | 随 llvm `22.1.8-2.1` |
| glibc、glibc-devel、glibc-locale | `2.40-1.14` | `2.40-1.14` | `2.40-1.16` |
| libstdc++、libstdc++-devel | `14.2.0-1.13` | `14.2.0-1.13` | `14.2.0-1.14` |
| cmake | `3.31.2-1.13` | `3.31.2-1.13` | `3.31.2-1.14` |
| ninja | `1.13.1-1.12` | `1.13.1-1.12` | `1.13.1-1.13` |
| python3 | `3.14.10-1.5` | `3.14.10-1.5` | `3.14.10-1.6` |
| python3-base、python3-devel | `3.14.10-1.6` | `3.14.10-1.6` | `3.14.10-1.7` |
| zlib、zlib-devel | `1.3.1-1.13` | `1.3.1-1.13` | `1.3.1-1.14` |
| libncurses6、ncurses-devel | `6.6-2.5` | `6.6-2.5` | `6.6-2.6` |
| patchelf（LLVM 根） | `0.16.1-1.11` | `0.16.1-1.11` | `0.16.1-1.12` |

实际编译 LLVM 用 `clang` / `clang++`，CMake 均报告 Clang **22.1.8** 和 `Linker detection: LLD`。历史快照产出时用的 bootstrap RPM release 是 **1.11**，D 的 G4-D 与 1252647 均用 **2.1**。日志装包清单没有独立的 lld RPM。候选的 `packaging/llvm.spec` 第 957–958 行将 `lld`、`ld.lld` 装入 llvm。G4-D 本地日志保留在 `archive/keep-196/evidence/D-G4-rpm-build.log`，第 112、142、145 行记录 libllvm、llvm、clang 的版本，第 513–514、722 行记录编译器与链接器。 [G4-D 运行背景](193_night.md) · [G4-D 保留收据](196_cleanup.md)

## D profile 与重跑输入

**重跑复用现有 D profile 对。** 保持 1252646 的 LLVM 提交 `ada9d62ef21896ec5cd5516a43ffb7a0912c0180`、Base-Dev 输入快照、PGO 编译选项与 manifest 的 D 行，只加入 patchelf 修复源码。补丁针对 ARM 加速包的解释器改写。G4-D 与同一快照的 1252647 已观察到相同的 bootstrap 工具链 version-release。如果重跑实际装入的编译器或链接器有变化，即使 LLVM 源码和选项相同，也可能改变代码生成和布局。以该次 QB 的 D profile SHA256、PGO 检查及 BOLT stale 门禁为准。两项 stale 比率均须 ≤5%，对照本地 G7-D 的 R **0.005088%**、S/N **0%**。另外核对两个加速包实际安装的 patchelf 来源，以及两套 ARM 下游构建能够启动加速 Clang。 [D 的 G7 结果](195_weekend.md) · [历史解释器改写故障](177_qb_toolchain.md)

QB 1252644 的 manifest 显示修复版 patchelf 源码为 `3839c407bf2f72fe61d999508515838160235197`，其两个加速包都安装了 `0.16.1-2.2`。重跑可显式加入这一已实测提交，或加入已合入且经确认含相同修复的提交。RPM release 因项目重打包可能不同，验收时应同时核对源码提交与实际安装记录。若无法将修复提交加入 QB，可等 Base-Dev 发布同时含修复版 patchelf 与 `d690b3a1` 或后续 LLVM 基线的快照，再复核 bootstrap 和 stale 门禁。 [1252644 manifest](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261208.165145/builddata/manifest/tizen-base-toolchain_20261208.165145_standard.xml) · [1252644 aarch64 加速包日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261208.165145/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt) · [1252644 armv7l 加速包日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261208.165145/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt)

1252646 在下载原快照的 NGBS 构建根时退出。该分卷本次只读 HEAD 返回 HTTP 200，长度为 1,073,741,824 B。1252647 也已从同一输入快照完成三架构构建。 [失败与对照证据](205_qb_audit.md) · [源分卷](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007/repos/standard/.NGBS-ROOT/archive_ngbs_root.tar.zst_011)
