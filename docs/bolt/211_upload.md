# 211 · 三组 QuickBuild 审计与上传条件

**停止上传。Tizen-Base 1254247 在源码同步阶段被 QB 分支策略拒绝，LLVM 未进入构建，缺少上传条件要求的 Tizen-Base LLVM PASS。** 1254243 Successful、1254245 Successful、1254247 Failed。Gerrit 变更 URL 和上传提交均无。候选分支保留。三组均已完成审计。 [观察记录](../../tools/bolt/results/task211/observations.json)

## 冻结输入

三组触发输入的 LLVM 提交均为 `02700c69a19afcd5b3ae0fb3a3fb3d75318f9f8a`，对应 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`。Toolchain 触发输入中的 keyutils 提交与只读查询取得的 `sandbox/liushanshan/lld` 头一致。Base-Dev 的触发输入固定了 364303。 [keyutils 分支头](../../tools/bolt/results/task211/keyutils-head.tsv) · [LLVM 分支头](../../tools/bolt/results/task211/llvm-heads-before.tsv)

| QB | 项目 | 快照 | 附加输入 | QB 状态 |
| --- | --- | --- | --- | --- |
| [QB 1254243](https://quickbuild.tizen.org/build/1254243/overview) | Tizen-Base-Dev | `tizen-base-dev_20261127.025007` | `patchelf@3839c407bf2f72fe61d999508515838160235197` | Successful |
| [QB 1254245](https://quickbuild.tizen.org/build/1254245/overview) | Tizen-Base-Toolchain | `tizen-base-toolchain_20261127.122133` | `keyutils@0a9e43517f714749ef64c40865789ce6a78d6707` | Successful |
| [QB 1254247](https://quickbuild.tizen.org/build/1254247/overview) | Tizen-Base | `tizen-base_20261205.142324` | 无 | Failed |

最终观察时间为 `2026-12-09T13:05:45-08:00`。

## 审计

### [QB 1254243](https://quickbuild.tizen.org/build/1254243/overview) · Tizen-Base-Dev

[归档证据](../../tools/bolt/results/task211/1254243/audit.json)

| 架构 | LLVM | 成功数 | 失败 | 阻塞 | 无法解析 |
| --- | --- | ---: | --- | --- | --- |
| x86_64 | succeeded | 264 | 无 | 无 | 无 |
| aarch64 | succeeded | 259 | 无 | 无 | 无 |
| armv7l | succeeded | 258 | 无 | 无 | 无 |

与同项目 205/210 中的旧逻辑 QB 1253246 对比。 [对照 QB](https://quickbuild.tizen.org/build/1253246)

| 架构 | 新失败 | 共同失败 | 新阻塞 | 新无法解析 |
| --- | --- | --- | --- | --- |
| x86_64 | 无 | 无 | 无 | 无 |
| aarch64 | 无 | 无 | 无 | 无 |
| armv7l | 无 | 无 | 无 | 无 |

- x86_64 `qemu-accel-aarch64` 的 patchelf 为 0.16.1-2.2。 [qemu-accel-aarch64 日志](https://quickbuild.tizen.org/download/1254243/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/logfiles/standard/x86_64/qemu-accel-aarch64.txt)

- x86_64 `qemu-accel-armv7l` 的 patchelf 为 0.16.1-2.2。 [qemu-accel-armv7l 日志](https://quickbuild.tizen.org/download/1254243/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/logfiles/standard/x86_64/qemu-accel-armv7l.txt)

x86_64 日志第 738 行选中 D profile 对，Source 及 manifest SHA256 均核对通过。 [LLVM worker 原文](https://quickbuild.tizen.org/download/1254243/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/logfiles/standard/x86_64/llvm.txt)

- `D-clang.profdata.xz`，解压后 SHA256 `0c44aff4a54b07716e1946da621c8ccb635b28f4c21cc4e88c86648bbe5fe32b`。
- `D-clang.fdata.xz`，解压后 SHA256 `30a056428480779fe05212b0a63cdc5ad1481ca876692eaa5cda90a71e6e34a0`。

| Ninja 门禁 | 秒 | worker | ninja_calls | 距 120 秒余量 | 违规 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 46.936 | 4 | 60 | 73.064 | 0 |
| 2 | 43.121 | 4 | 60 | 76.879 | 0 |

运行时审计 `PASS`。 strip `PASS`。转换器重试 0 次。

负载审计检查 405 个文件、5828 个归档成员。

BOLT stale 第 24856 行。N/M/S/U/Q = 19655 / 164410 / 0 / 1 / 601，R = 0.005088%，S/N = 0.000000%。
### [QB 1254245](https://quickbuild.tizen.org/build/1254245/overview) · Tizen-Base-Toolchain

[归档证据](../../tools/bolt/results/task211/1254245/audit.json)

| 架构 | LLVM | 成功数 | 失败 | 阻塞 | 无法解析 |
| --- | --- | ---: | --- | --- | --- |
| x86_64 | succeeded | 264 | 无 | 无 | 无 |
| aarch64 | succeeded | 259 | 无 | 无 | 无 |
| armv7l | succeeded | 258 | 无 | 无 | 无 |

与同项目 205/210 中的旧逻辑 QB 1252644 对比。 [对照 QB](https://quickbuild.tizen.org/build/1252644)

| 架构 | 新失败 | 共同失败 | 新阻塞 | 新无法解析 |
| --- | --- | --- | --- | --- |
| x86_64 | 无 | 无 | 无 | 无 |
| aarch64 | 无 | 无 | 无 | 无 |
| armv7l | 无 | 无 | 无 | 无 |

- x86_64 `qemu-accel-aarch64` 的 patchelf 为 0.16.1-1.13。 [qemu-accel-aarch64 日志](https://quickbuild.tizen.org/download/1254245/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/logfiles/standard/x86_64/qemu-accel-aarch64.txt)

- x86_64 `qemu-accel-armv7l` 的 patchelf 为 0.16.1-1.13。 [qemu-accel-armv7l 日志](https://quickbuild.tizen.org/download/1254245/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/logfiles/standard/x86_64/qemu-accel-armv7l.txt)

x86_64 日志第 785 行选中 T profile 对，Source 及 manifest SHA256 均核对通过。 [LLVM worker 原文](https://quickbuild.tizen.org/download/1254245/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/logfiles/standard/x86_64/llvm.txt)

- `T-clang.profdata.xz`，解压后 SHA256 `39171c4a5fcb6166ac86d6d47ad16c7890527a73e66c26f035fb910288f496aa`。
- `T-clang.fdata.xz`，解压后 SHA256 `ca204830fa20c451ea9ebec6f50eb31c40f0be1b13445e9be6f90ab253b5f99a`。

| Ninja 门禁 | 秒 | worker | ninja_calls | 距 120 秒余量 | 违规 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 53.75 | 4 | 60 | 66.25 | 0 |
| 2 | 79.41 | 4 | 60 | 40.59 | 0 |

运行时审计 `PASS`。 strip `PASS`。转换器重试 1 次。

```text
[ 5318s] ARCHIVE_MEMBER_RETRY usr/lib64/libclangAST.a Disasm.cpp.o 8589934592 PASS
```

负载审计检查 405 个文件、5828 个归档成员。

BOLT stale 第 24911 行。N/M/S/U/Q = 19654 / 164410 / 1 / 1 / 600，R = 0.010176%，S/N = 0.005088%。
### [QB 1254247](https://quickbuild.tizen.org/build/1254247/overview) · Tizen-Base

触发输入与控制日志均记录 `02700c69a19afcd5b3ae0fb3a3fb3d75318f9f8a`，LLVM 未构建。控制日志第 2213 行，阶段 `Src_Server_Sync`。R、S/N、Ninja 门禁和 ARM 加速包均无本轮实测。 [前后各 40 行原文](../../tools/bolt/results/task211/1254247/failure-context.txt) · [控制日志](https://quickbuild.tizen.org/build/1254247/log)

```text
15:01:47,147 INFO  - Exception: ['!!!!!!!! GBS_QB_Error_Start', 'Branch Policy Violation on git : platform/upstream/llvm  commit id : 02700c69a19afcd5b3ae0fb3a3fb3d75318f9f8a', '!!!!!!!! GBS_QB_Error_End']
```

这是 QB 源码同步的分支策略拒绝。该次没有 GBS worker 结果，三架构的包结果均为未开始。

## 上传资格

三方评审文件身份和结论已核对，评审对象为包含 READY 的 `06de4ccbf3bfed918a932fa54183a3570a3437d8`，tree `b58acaab195ca09ad9c5b53a93cda99fc5e1a4f9`。本次只读分支查询时，`tizen_base` 为 `d690b3a182db27ea100b574c5b31c352ffc90aef`。由于 Base 组未取得 LLVM PASS，未执行上传步骤，也未删除候选分支。需要一轮能进入 LLVM 包构建的 Tizen-Base QB 才能按当前条件继续。 [评审文件摘要](../../tools/bolt/results/task211/review-receipts.json) · [209 验证](209_toolchain_detection.md)

## Gerrit 评论草稿

草稿按当前证据更新。 [草稿文件](../../tools/bolt/results/task211/gerrit-comment-draft.txt)

```text
Enable Clang PGO by default on x86_64 and select the profile pair
from the initial _toolchain value. Clang selects the
Tizen-Base-Toolchain pair. An undefined value selects the
Tizen-Base-Dev pair, including Tizen-Base, Base-X and Base-SC if
their value is undefined. Other defined values keep the baseline
build. Define _without_clang_pgo to disable PGO. ARM keeps the
baseline configuration.

The build verifies the READY manifest and asset digests, checks
Ninja commands with the Clang driver before the build and after BOLT
reconfiguration, and audits the runtime dependencies in the package.
The BOLT stale limits stay at five percent for both ratios, and the
strip check preserves the loaded image.

Tizen-Base-Dev: https://quickbuild.tizen.org/build/1254243
The build passed. Selected the D profile pair.
BOLT stale R was 0.005088% and S/N was 0.000000%.
The two Ninja checks took 46.936 s and 43.121 s.

Tizen-Base-Toolchain: https://quickbuild.tizen.org/build/1254245
The build passed with the pending keyutils fix for lld. Selected the T profile pair.
BOLT stale R was 0.010176% and S/N was 0.005088%.
The two Ninja checks took 53.750 s and 79.410 s.

Tizen-Base: https://quickbuild.tizen.org/build/1254247
The source branch policy stopped the job before the LLVM build.
No profile was loaded and no gate values were produced.

In the Toolchain benchmarks, PGO with BOLT reduced compilation CPU
time by 17-20% against unoptimized Clang and by about 4% against
BOLT alone. The compiled object files were byte-for-byte identical.
Base-Dev benchmark results are pending.
```
