# 205 · 四组 QuickBuild 审计

四组实际构建审计 1 PASS、1 FAIL、2 待完成或待核实。 **整体暂不满足进入 READY 的条件。** 两组 Toolchain 实际使用 361324 PS3，指定的 PS6 尚未覆盖。

| QB | 项目 | 模式 | QB 状态 | 实际构建审计 | x86_64 LLVM 门禁 | 指定输入 |
|---|---|---|---|---|---|---|
| [1252644](https://quickbuild.tizen.org/build/1252644) | Tizen-Base-Toolchain | PGO+BOLT | Running | 运行中 | 待核实 | FAIL（361324 实际为 PS3） |
| [1252645](https://quickbuild.tizen.org/build/1252645) | Tizen-Base-Toolchain | 无宏对照 | Running | 运行中 | 待核实 | FAIL（361324 实际为 PS3） |
| [1252646](https://quickbuild.tizen.org/build/1252646) | Tizen-Base-Dev | PGO+BOLT | Failed | FAIL | 未运行 | PASS |
| [1252647](https://quickbuild.tizen.org/build/1252647) | Tizen-Base-Dev | 无宏对照 | Successful | PASS | PASS | PASS |

实际构建审计按冻结的实际输入、三架构包结果及 x86_64 门禁判断。指定输入一列另核对预期的 361324 PS6。 阶段性结果中的待核实不算通过。

首次观察于 `2026-12-08T08:57:42-08:00` 记录，最近一次于 `2026-12-08T14:27:42-08:00` 记录。 在途组每 30 分钟复查，最多 10 小时。[状态记录](../../tools/bolt/results/task205/observations.json)

## 输入及对照

| QB | QB 触发输入 LLVM | 对应分支 | 输入快照 | 361324 | 其他输入 | PST 开始 |
|---|---|---|---|---|---|---|
| [1252644](https://quickbuild.tizen.org/build/1252644) | `ada9d62ef21896ec5cd5516a43ffb7a0912c0180` | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | [tizen-base-toolchain_20261127.122133](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133) | PS3，`0a9e43517f714749ef64c40865789ce6a78d6707` | `platform/upstream/patchelf@3839c407bf2f72fe61d999508515838160235197` | 2026-12-08 08:51:45 |
| [1252645](https://quickbuild.tizen.org/build/1252645) | `5ad2a9f7b61f5471d19090751fe764d7b1b513a9` | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | [tizen-base-toolchain_20261127.122133](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133) | PS3，`0a9e43517f714749ef64c40865789ce6a78d6707` | `platform/upstream/patchelf@3839c407bf2f72fe61d999508515838160235197` | 2026-12-08 08:52:38 |
| [1252646](https://quickbuild.tizen.org/build/1252646) | `ada9d62ef21896ec5cd5516a43ffb7a0912c0180` | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | [tizen-base-dev_20261127.025007](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007) | 触发输入未添加 | 无 | 2026-12-08 08:53:53 |
| [1252647](https://quickbuild.tizen.org/build/1252647) | `5ad2a9f7b61f5471d19090751fe764d7b1b513a9` | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | [tizen-base-dev_20261127.025007](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007) | 触发输入未添加 | 无 | 2026-12-08 08:54:30 |

分支由 QB 固定输入提交与只读远端 ref 对照。361324 的 PS3 与 PS6 分别指向 `0a9e43517f714749ef64c40865789ce6a78d6707` 和 `cff56ce20c494f2728bb1da606c75230a54cefb5`。 [LLVM 远端头](../../tools/bolt/results/task205/llvm-refs.tsv) · [361324 patch set refs](../../tools/bolt/results/task205/keyutils-refs.tsv)

历史基线为 Toolchain [1241535](https://quickbuild.tizen.org/build/1241535) 与 Base-Dev [1241534](https://quickbuild.tizen.org/build/1241534)（批次 1），Toolchain 另与旧 PGO+BOLT 候选 [1246202](https://quickbuild.tizen.org/build/1246202) 比较。跨项目不作包级差分。 [三份历史 GBS Reports 包状态](../../tools/bolt/results/task205/references.json)

已从固定测试提交独立计算 T/D 四个 Source 的压缩和解压后 SHA256、字节数，逐项与 manifest 比较。此检查只验证提交里的资产，构建中的实际选择由各组日志核对。 [实际哈希与 manifest 记录](../../tools/bolt/results/task205/expected-profiles.json)

## QB 1252644 · Tizen-Base-Toolchain

等待终态和包构建报告。

## QB 1252645 · Tizen-Base-Toolchain

等待终态和包构建报告。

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

`PGO_PROFILE_FALLBACK` 出现。配对资产引用、profile-use 或 CMake profdata 参数、PGO 门禁、pgo-post、8 GiB 重试参数的日志命中数依次为 0 / 0 / 0 / 0 / 0。旧版 BOLT 的 profile 独立于配对资产。

| BOLT | N | M | S | U | Q | R | S/N |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 23592 | 144038 | 23 | 1 | 383 | 0.101725% | 0.097491% |

strip 门禁 PASS，BOLT post 门禁 PASS，归档转换器重试 0 次。

### ARM 加速包和失败日志

- aarch64 加速包在 x86_64 的日志状态为 succeeded，patchelf `0.16.1-1.13`。 [日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261208.165429/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt)
- armv7l 加速包在 x86_64 的日志状态为 succeeded，patchelf `0.16.1-1.13`。 [日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261208.165429/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt)

