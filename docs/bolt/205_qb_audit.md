# 205 · 四组 QuickBuild 审计

**四组审计已完成，实际构建 3 PASS、1 FAIL，暂不满足进入 READY 的条件。** Base-Dev PGO+BOLT 组在下载 NGBS 构建根时失败，未进入 LLVM 包构建。Toolchain 两组均通过三架构包构建和 LLVM 门禁，实际使用 361324 PS3，指定的 PS6 尚未覆盖。

| QB | 项目 | 模式 | QB 状态 | 实际构建审计 | x86_64 LLVM 门禁 | 指定输入 |
|---|---|---|---|---|---|---|
| [1252644](https://quickbuild.tizen.org/build/1252644) | Tizen-Base-Toolchain | PGO+BOLT | Successful | PASS | PASS | FAIL（361324 实际为 PS3） |
| [1252645](https://quickbuild.tizen.org/build/1252645) | Tizen-Base-Toolchain | 无宏对照 | Successful | PASS | PASS | FAIL（361324 实际为 PS3） |
| [1252646](https://quickbuild.tizen.org/build/1252646) | Tizen-Base-Dev | PGO+BOLT | Failed | FAIL | 未运行 | PASS |
| [1252647](https://quickbuild.tizen.org/build/1252647) | Tizen-Base-Dev | 无宏对照 | Successful | PASS | PASS | PASS |

实际构建审计按冻结的实际输入、三架构包结果及 x86_64 门禁判断。指定输入一列另核对预期的 361324 PS6。 阶段性结果中的待核实不算通过。

首次观察于 `2026-12-08T08:57:42-08:00` 记录，最近一次于 `2026-12-08T15:57:42-08:00` 记录。 在途组每 30 分钟复查，最多 10 小时。[状态记录](../../tools/bolt/results/task205/observations.json)

## 输入及对照

| QB | QB 触发输入 LLVM | 对应分支 | 输入快照 | 361324 | 其他输入 | PST 开始 |
|---|---|---|---|---|---|---|
| [1252644](https://quickbuild.tizen.org/build/1252644) | `ada9d62ef21896ec5cd5516a43ffb7a0912c0180` | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | [tizen-base-toolchain_20261127.122133](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133) | PS3，`0a9e43517f714749ef64c40865789ce6a78d6707` | `platform/upstream/patchelf@3839c407bf2f72fe61d999508515838160235197` | 2026-12-08 08:51:46 |
| [1252645](https://quickbuild.tizen.org/build/1252645) | `5ad2a9f7b61f5471d19090751fe764d7b1b513a9` | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | [tizen-base-toolchain_20261127.122133](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133) | PS3，`0a9e43517f714749ef64c40865789ce6a78d6707` | `platform/upstream/patchelf@3839c407bf2f72fe61d999508515838160235197` | 2026-12-08 08:52:38 |
| [1252646](https://quickbuild.tizen.org/build/1252646) | `ada9d62ef21896ec5cd5516a43ffb7a0912c0180` | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | [tizen-base-dev_20261127.025007](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007) | 触发输入未添加 | 无 | 2026-12-08 08:53:53 |
| [1252647](https://quickbuild.tizen.org/build/1252647) | `5ad2a9f7b61f5471d19090751fe764d7b1b513a9` | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | [tizen-base-dev_20261127.025007](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007) | 触发输入未添加 | 无 | 2026-12-08 08:54:30 |

分支由 QB 固定输入提交与只读远端 ref 对照。361324 的 PS3 与 PS6 分别指向 `0a9e43517f714749ef64c40865789ce6a78d6707` 和 `cff56ce20c494f2728bb1da606c75230a54cefb5`。 [LLVM 远端头](../../tools/bolt/results/task205/llvm-refs.tsv) · [361324 patch set refs](../../tools/bolt/results/task205/keyutils-refs.tsv)

历史基线为 Toolchain [1241535](https://quickbuild.tizen.org/build/1241535) 与 Base-Dev [1241534](https://quickbuild.tizen.org/build/1241534)（批次 1），Toolchain 另与旧 PGO+BOLT 候选 [1246202](https://quickbuild.tizen.org/build/1246202) 比较。跨项目不作包级差分。 [三份历史 GBS Reports 包状态](../../tools/bolt/results/task205/references.json)

已从固定测试提交独立计算 T/D 四个 Source 的压缩和解压后 SHA256、字节数，逐项与 manifest 比较。此检查只验证提交里的资产，构建中的实际选择由各组日志核对。 [实际哈希与 manifest 记录](../../tools/bolt/results/task205/expected-profiles.json)

## QB 1252644 · Tizen-Base-Toolchain

QB 概览总时长 `6 hours 57 minutes 3 seconds`。 [GBS Reports](https://quickbuild.tizen.org/download/1252644/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/index.html) · [含日志 SHA256、行号与门禁原文的审计记录](../../tools/bolt/results/task205/1252644/audit.json)

QB 构建控制日志第 128 行的 `build_pkg_list_dic` 记录 `platform/upstream/keyutils@0a9e43517f714749ef64c40865789ce6a78d6707`，`platform/upstream/llvm@ada9d62ef21896ec5cd5516a43ffb7a0912c0180`，`platform/upstream/patchelf@3839c407bf2f72fe61d999508515838160235197`。 同类 4 行均与输入匹配。 [控制日志](https://quickbuild.tizen.org/build/1252648/log)

QB 构建控制日志第 1736 行的 `build_pkg_list_dic` 记录 `platform/upstream/keyutils@0a9e43517f714749ef64c40865789ce6a78d6707`，`platform/upstream/llvm@ada9d62ef21896ec5cd5516a43ffb7a0912c0180`，`platform/upstream/patchelf@3839c407bf2f72fe61d999508515838160235197`。 同类 2 行均与输入匹配。 [控制日志](https://quickbuild.tizen.org/build/1252644/log)

发布 manifest `tizen-base-toolchain_20261208.165145` 中 LLVM 为 `ada9d62ef21896ec5cd5516a43ffb7a0912c0180`，keyutils 为 `0a9e43517f714749ef64c40865789ce6a78d6707`。 [匹配的发布 manifest](../../tools/bolt/results/task205/1252644/manifest.xml)

| 架构 | LLVM 包 | 成功包数 | 失败 | 阻塞 | 无法解析 |
|---|---|---:|---|---|---|
| x86_64 | succeeded | 264 | 无 | 无 | 无 |
| aarch64 | succeeded | 259 | 无 | 无 | 无 |
| armv7l | succeeded | 258 | 无 | 无 | 无 |

| 架构 | 对照 QB | 新失败 | 已修复 | 共同失败 | 原失败但本次未成功或失败 |
|---|---|---|---|---|---|
| x86_64 | [1241535](https://quickbuild.tizen.org/build/1241535) | 无 | `elfutils`、`keyutils`、`libtirpc`、`ncurses`、`procps-ng`、`python3`、`util-linux`、`zlib` | 无 | 无 |
| x86_64 | [1246202](https://quickbuild.tizen.org/build/1246202) | 无 | 无 | 无 | 无 |
| aarch64 | [1241535](https://quickbuild.tizen.org/build/1241535) | 无 | 无 | 无 | 无 |
| aarch64 | [1246202](https://quickbuild.tizen.org/build/1246202) | 无 | 无 | 无 | 无 |
| armv7l | [1241535](https://quickbuild.tizen.org/build/1241535) | 无 | 无 | 无 | 无 |
| armv7l | [1246202](https://quickbuild.tizen.org/build/1246202) | 无 | 无 | 无 | 无 |

### x86_64 LLVM

包构建耗时 12189 秒，取 worker 日志结束时间戳。 [原始日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261208.165145/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt)。
- `[    0s] 504150b41f5c started "build llvm.spec" at Tue Dec  8 19:19:33 UTC 2026.`
- `[12189s] 504150b41f5c finished "build llvm.spec" at Tue Dec  8 22:42:42 UTC 2026.`

| 所选 Source | 压缩 SHA256 | 解压后 SHA256 | 构建中校验 |
|---|---|---|---|
| `T-clang.profdata.xz` | `e5a76509871f9f97bfd3f58e23f7d542e4d221dde72b97d164e4699614c03673` | `39171c4a5fcb6166ac86d6d47ad16c7890527a73e66c26f035fb910288f496aa` | PASS |
| `T-clang.fdata.xz` | `25ef3f1cfd9f42ce3e7643643591e0e48c1f0a7d514db745dabd3a10cf49fe0f` | `ca204830fa20c451ea9ebec6f50eb31c40f0be1b13445e9be6f90ab253b5f99a` | PASS |

| Ninja 门禁 | 秒 | worker | ninja_calls | 距 120 秒预算 |
|---|---:|---:|---:|---:|
| 1 | 57.634 | 4 | 60 | 62.366 秒 |
| 2 | 68.528 | 4 | 60 | 51.472 秒 |

```text
[  159s] PGO_NINJA_TIMING {"seconds": 57.634, "affinity_cpus": 48, "workers": 4, "ninja_calls": 60}
[ 3628s] PGO_NINJA_TIMING {"seconds": 68.528, "affinity_cpus": 48, "workers": 4, "ninja_calls": 60}
```

两次 Ninja 检查均为 0 条违规。

```text
[  159s] PGO_NINJA_CHECK {"edges": 23342, "compile": 6231, "profile_use": 5357, "runtime_compile": 874, "driver_commands": 6448, "planned_runtime_drivers": 2, "violation_count": 0, "violations": []}
[ 3628s] PGO_NINJA_CHECK {"edges": 23775, "compile": 6337, "profile_use": 5463, "runtime_compile": 874, "driver_commands": 6559, "planned_runtime_drivers": 0, "violation_count": 0, "violations": []}
```

运行时依赖审计 `PASS`，共检查 405 个文件。包括 270 个归档、2 个对象、110 个可执行文件和 23 个共享库，覆盖 5,828 个归档成员。

| BOLT | N | M | S | U | Q | R | S/N |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 19654 | 164410 | 1 | 1 | 600 | 0.010176% | 0.005088% |

两项 stale 比率均低于 5% 门限。本地 T 参考值为 R 0.005088%、S/N 0%。本次分别增加 0.005088 和 0.005088 个百分点。

strip 门禁 PASS。PT_PHDR、承载 BOLT 代码的 PT_LOAD 和 GNU_EH_FRAME 的文件偏移各前移 2 MiB，日志标记为 `file-offset-moved`。BOLT post 门禁 PASS。唯一一次归档重试成功。

```text
[ 6590s] ARCHIVE_MEMBER_RETRY usr/lib64/libclangAST.a Disasm.cpp.o 8589934592 PASS
```

### ARM 加速包和失败日志

- aarch64 加速包在 x86_64 的日志状态为 succeeded，patchelf `0.16.1-2.2`。 [日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261208.165145/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt)
- armv7l 加速包在 x86_64 的日志状态为 succeeded，patchelf `0.16.1-2.2`。 [日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261208.165145/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt)

## QB 1252645 · Tizen-Base-Toolchain

QB 概览总时长 `6 hours 35 minutes 35 seconds`。 [GBS Reports](https://quickbuild.tizen.org/download/1252645/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/index.html) · [含日志 SHA256、行号与门禁原文的审计记录](../../tools/bolt/results/task205/1252645/audit.json)

QB 构建控制日志第 128 行的 `build_pkg_list_dic` 记录 `platform/upstream/keyutils@0a9e43517f714749ef64c40865789ce6a78d6707`，`platform/upstream/llvm@5ad2a9f7b61f5471d19090751fe764d7b1b513a9`，`platform/upstream/patchelf@3839c407bf2f72fe61d999508515838160235197`。 同类 4 行均与输入匹配。 [控制日志](https://quickbuild.tizen.org/build/1252650/log)

QB 构建控制日志第 1736 行的 `build_pkg_list_dic` 记录 `platform/upstream/keyutils@0a9e43517f714749ef64c40865789ce6a78d6707`，`platform/upstream/llvm@5ad2a9f7b61f5471d19090751fe764d7b1b513a9`，`platform/upstream/patchelf@3839c407bf2f72fe61d999508515838160235197`。 同类 2 行均与输入匹配。 [控制日志](https://quickbuild.tizen.org/build/1252645/log)

发布 manifest `tizen-base-toolchain_20261208.165238` 中 LLVM 为 `5ad2a9f7b61f5471d19090751fe764d7b1b513a9`，keyutils 为 `0a9e43517f714749ef64c40865789ce6a78d6707`。 [匹配的发布 manifest](../../tools/bolt/results/task205/1252645/manifest.xml)

| 架构 | LLVM 包 | 成功包数 | 失败 | 阻塞 | 无法解析 |
|---|---|---:|---|---|---|
| x86_64 | succeeded | 264 | 无 | 无 | 无 |
| aarch64 | succeeded | 259 | 无 | 无 | 无 |
| armv7l | succeeded | 258 | 无 | 无 | 无 |

| 架构 | 对照 QB | 新失败 | 已修复 | 共同失败 | 原失败但本次未成功或失败 |
|---|---|---|---|---|---|
| x86_64 | [1241535](https://quickbuild.tizen.org/build/1241535) | 无 | `elfutils`、`keyutils`、`libtirpc`、`ncurses`、`procps-ng`、`python3`、`util-linux`、`zlib` | 无 | 无 |
| x86_64 | [1246202](https://quickbuild.tizen.org/build/1246202) | 无 | 无 | 无 | 无 |
| aarch64 | [1241535](https://quickbuild.tizen.org/build/1241535) | 无 | 无 | 无 | 无 |
| aarch64 | [1246202](https://quickbuild.tizen.org/build/1246202) | 无 | 无 | 无 | 无 |
| armv7l | [1241535](https://quickbuild.tizen.org/build/1241535) | 无 | 无 | 无 | 无 |
| armv7l | [1246202](https://quickbuild.tizen.org/build/1246202) | 无 | 无 | 无 | 无 |

### x86_64 LLVM

包构建耗时 11133 秒，取 worker 日志结束时间戳。 [原始日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261208.165238/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt)。
- `[    0s] 2900a364e172 started "build llvm.spec" at Tue Dec  8 19:20:04 UTC 2026.`
- `[11133s] 2900a364e172 finished "build llvm.spec" at Tue Dec  8 22:25:37 UTC 2026.`

```text
[   69s] PGO_PROFILE_FALLBACK: llvm_pgo_project is not set; using baseline build options
```

配对资产引用、profile-use 或 CMake profdata 参数、PGO 门禁、pgo-post、8 GiB 重试参数的日志命中数依次为 0 / 0 / 0 / 0 / 0。旧版 BOLT 的 profile 独立于配对资产。

| BOLT | N | M | S | U | Q | R | S/N |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 23592 | 144038 | 1 | 1 | 383 | 0.008477% | 0.004239% |

strip 门禁 PASS，BOLT post 门禁 PASS，归档转换器重试 0 次。

### ARM 加速包和失败日志

- aarch64 加速包在 x86_64 的日志状态为 succeeded，patchelf `0.16.1-2.2`。 [日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261208.165238/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt)
- armv7l 加速包在 x86_64 的日志状态为 succeeded，patchelf `0.16.1-2.2`。 [日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261208.165238/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt)

## QB 1252646 · Tizen-Base-Dev

QB 概览总时长 `10 minutes 57 seconds`。 [日志 SHA256 与输入证据](../../tools/bolt/results/task205/1252646/audit.json)

QB 构建控制日志第 128 行的 `build_pkg_list_dic` 记录 `platform/upstream/keyutils@16e6e0a9032eff0090b9a677aa595fdee01788eb`，`platform/upstream/llvm@ada9d62ef21896ec5cd5516a43ffb7a0912c0180`，`platform/upstream/patchelf@c3c65fdd0e57a845cdef3b0c6dc74c5288130aa4`。 同类 4 行均与输入匹配。 [控制日志](https://quickbuild.tizen.org/build/1252651/log)

QB 构建控制日志第 1635 行的 `build_pkg_list_dic` 记录 `platform/upstream/keyutils@16e6e0a9032eff0090b9a677aa595fdee01788eb`，`platform/upstream/llvm@ada9d62ef21896ec5cd5516a43ffb7a0912c0180`，`platform/upstream/patchelf@c3c65fdd0e57a845cdef3b0c6dc74c5288130aa4`。 同类 2 行均与输入匹配。 [控制日志](https://quickbuild.tizen.org/build/1252646/log)

**FAIL · QB 基础设施。** 三架构共享的 NGBS 初始化在下载快照构建根时退出。 控制日志显示 `download_ngbs_root` 中的 HTTP 读取被重置，随后结果服务拒绝连接，因此本组没有三架构的包级矩阵。LLVM 包构建未开始，PGO、BOLT、归档转换与 ARM 加速包均无本组结果。

首错第 477 行，出现在归档分卷 `archive_ngbs_root.tar.zst_011` 的下载阶段。 [首错前后各 40 行原文](../../tools/bolt/results/task205/1252646/errors/ngbs-root-download.txt) · [控制日志](https://quickbuild.tizen.org/build/1252651/log)

```text
17:04:37,083 WARN  - ConnectionResetError: [Errno 104] Connection reset by peer
```

| 架构 | 包构建 | 失败、阻塞及无法解析包 |
|---|---|---|
| x86_64 | 未开始 | QB 未生成包级结果 |
| aarch64 | 未开始 | QB 未生成包级结果 |
| armv7l | 未开始 | QB 未生成包级结果 |

随后对同一归档分卷做只读 HEAD 请求，返回 HTTP 200。 [HEAD 响应摘要](../../tools/bolt/results/task205/1252646/snapshot-archive-head.txt)

## QB 1252647 · Tizen-Base-Dev

QB 概览总时长 `4 hours 50 minutes 17 seconds`。 [GBS Reports](https://quickbuild.tizen.org/download/1252647/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/index.html) · [含日志 SHA256、行号与门禁原文的审计记录](../../tools/bolt/results/task205/1252647/audit.json)

QB 构建控制日志第 128 行的 `build_pkg_list_dic` 记录 `platform/upstream/keyutils@16e6e0a9032eff0090b9a677aa595fdee01788eb`，`platform/upstream/llvm@5ad2a9f7b61f5471d19090751fe764d7b1b513a9`，`platform/upstream/patchelf@c3c65fdd0e57a845cdef3b0c6dc74c5288130aa4`。 同类 4 行均与输入匹配。 [控制日志](https://quickbuild.tizen.org/build/1252652/log)

QB 构建控制日志第 1635 行的 `build_pkg_list_dic` 记录 `platform/upstream/keyutils@16e6e0a9032eff0090b9a677aa595fdee01788eb`，`platform/upstream/llvm@5ad2a9f7b61f5471d19090751fe764d7b1b513a9`，`platform/upstream/patchelf@c3c65fdd0e57a845cdef3b0c6dc74c5288130aa4`。 同类 2 行均与输入匹配。 [控制日志](https://quickbuild.tizen.org/build/1252647/log)

发布 manifest `tizen-base-dev_20261208.165429` 中 LLVM 为 `5ad2a9f7b61f5471d19090751fe764d7b1b513a9`，keyutils 为 `16e6e0a9032eff0090b9a677aa595fdee01788eb`。 [匹配的发布 manifest](../../tools/bolt/results/task205/1252647/manifest.xml)

| 架构 | LLVM 包 | 成功包数 | 失败 | 阻塞 | 无法解析 |
|---|---|---:|---|---|---|
| x86_64 | succeeded | 264 | 无 | 无 | 无 |
| aarch64 | succeeded | 259 | 无 | 无 | 无 |
| armv7l | succeeded | 258 | 无 | 无 | 无 |

| 架构 | 对照 QB | 新失败 | 已修复 | 共同失败 | 原失败但本次未成功或失败 |
|---|---|---|---|---|---|
| x86_64 | [1241534](https://quickbuild.tizen.org/build/1241534) | 无 | 无 | 无 | 无 |
| aarch64 | [1241534](https://quickbuild.tizen.org/build/1241534) | 无 | 无 | 无 | 无 |
| armv7l | [1241534](https://quickbuild.tizen.org/build/1241534) | 无 | 无 | 无 | 无 |

### x86_64 LLVM

包构建耗时 5190 秒，取 worker 日志结束时间戳。 [原始日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261208.165429/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt)。
- `[    0s] 58c09e0f232d started "build llvm.spec" at Tue Dec  8 17:08:59 UTC 2026.`
- `[ 5190s] 58c09e0f232d finished "build llvm.spec" at Tue Dec  8 18:35:29 UTC 2026.`

```text
[   39s] PGO_PROFILE_FALLBACK: llvm_pgo_project is not set; using baseline build options
```

配对资产引用、profile-use 或 CMake profdata 参数、PGO 门禁、pgo-post、8 GiB 重试参数的日志命中数依次为 0 / 0 / 0 / 0 / 0。旧版 BOLT 的 profile 独立于配对资产。

| BOLT | N | M | S | U | Q | R | S/N |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 23592 | 144038 | 23 | 1 | 383 | 0.101725% | 0.097491% |

strip 门禁 PASS，BOLT post 门禁 PASS，归档转换器重试 0 次。

### ARM 加速包和失败日志

- aarch64 加速包在 x86_64 的日志状态为 succeeded，patchelf `0.16.1-1.13`。 [日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261208.165429/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt)
- armv7l 加速包在 x86_64 的日志状态为 succeeded，patchelf `0.16.1-1.13`。 [日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261208.165429/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt)

