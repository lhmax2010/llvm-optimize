# 205 · 四组 QuickBuild 审计

四组实际构建审计 0 PASS、0 FAIL、4 待完成或待核实。 **整体暂不满足进入 READY 的条件。** 两组 Toolchain 实际使用 361324 PS3，指定的 PS6 尚未覆盖。

| QB | 项目 | 模式 | QB 状态 | 实际构建审计 | x86_64 LLVM 门禁 | 指定输入 |
|---|---|---|---|---|---|---|
| [1252644](https://quickbuild.tizen.org/build/1252644) | Tizen-Base-Toolchain | PGO+BOLT | Running | 运行中 | 待核实 | FAIL（361324 实际为 PS3） |
| [1252645](https://quickbuild.tizen.org/build/1252645) | Tizen-Base-Toolchain | 无宏对照 | Running | 运行中 | 待核实 | FAIL（361324 实际为 PS3） |
| [1252646](https://quickbuild.tizen.org/build/1252646) | Tizen-Base-Dev | PGO+BOLT | Failed | 未核实 | 待核实 | 触发输入符合预期，待核实实际提交 |
| [1252647](https://quickbuild.tizen.org/build/1252647) | Tizen-Base-Dev | 无宏对照 | Running | 运行中 | 待核实 | 触发输入符合预期，待核实实际提交 |

实际构建审计按冻结的实际输入、三架构包结果及 x86_64 门禁判断。指定输入一列另核对预期的 361324 PS6。 阶段性结果中的待核实不算通过。

首次观察于 `2026-12-08T08:57:42-08:00` 记录，最近一次于 `2026-12-08T09:27:42-08:00` 记录。 在途组每 30 分钟复查，最多 10 小时。[状态记录](../../tools/bolt/results/task205/observations.json)

## 输入及对照

| QB | QB 触发输入 LLVM | 对应分支 | 输入快照 | 361324 | 其他输入 | PST 开始 |
|---|---|---|---|---|---|---|
| [1252644](https://quickbuild.tizen.org/build/1252644) | `ada9d62ef21896ec5cd5516a43ffb7a0912c0180` | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | [tizen-base-toolchain_20261127.122133](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133) | PS3，`0a9e43517f714749ef64c40865789ce6a78d6707` | `platform/upstream/patchelf@3839c407bf2f72fe61d999508515838160235197` | 2026-12-08 08:51:45 |
| [1252645](https://quickbuild.tizen.org/build/1252645) | `5ad2a9f7b61f5471d19090751fe764d7b1b513a9` | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | [tizen-base-toolchain_20261127.122133](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133) | PS3，`0a9e43517f714749ef64c40865789ce6a78d6707` | `platform/upstream/patchelf@3839c407bf2f72fe61d999508515838160235197` | 2026-12-08 08:52:38 |
| [1252646](https://quickbuild.tizen.org/build/1252646) | `ada9d62ef21896ec5cd5516a43ffb7a0912c0180` | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | [tizen-base-dev_20261127.025007](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007) | 触发输入未添加 | 无 | 2026-12-08 08:53:53 |
| [1252647](https://quickbuild.tizen.org/build/1252647) | `5ad2a9f7b61f5471d19090751fe764d7b1b513a9` | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | [tizen-base-dev_20261127.025007](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007) | 触发输入未添加 | 无 | 2026-12-08 08:54:29 |

分支由 QB 固定输入提交与只读远端 ref 对照。361324 的 PS3 与 PS6 分别指向 `0a9e43517f714749ef64c40865789ce6a78d6707` 和 `cff56ce20c494f2728bb1da606c75230a54cefb5`。 [LLVM 远端头](../../tools/bolt/results/task205/llvm-refs.tsv) · [361324 patch set refs](../../tools/bolt/results/task205/keyutils-refs.tsv)

历史基线为 Toolchain [1241535](https://quickbuild.tizen.org/build/1241535) 与 Base-Dev [1241534](https://quickbuild.tizen.org/build/1241534)（批次 1），Toolchain 另与旧 PGO+BOLT 候选 [1246202](https://quickbuild.tizen.org/build/1246202) 比较。跨项目不作包级差分。 [三份历史 GBS Reports 包状态](../../tools/bolt/results/task205/references.json)

已从固定测试提交独立计算 T/D 四个 Source 的压缩和解压后 SHA256、字节数，逐项与 manifest 比较。此检查只验证提交里的资产，构建中的实际选择由各组日志核对。 [实际哈希与 manifest 记录](../../tools/bolt/results/task205/expected-profiles.json)

## QB 1252644 · Tizen-Base-Toolchain

等待终态和包构建报告。

## QB 1252645 · Tizen-Base-Toolchain

等待终态和包构建报告。

## QB 1252646 · Tizen-Base-Dev

审计证据待补齐。GBS Reports matrix unavailable。

## QB 1252647 · Tizen-Base-Dev

等待终态和包构建报告。

