# 233 · Unified 修复验证与 QB 构建时间观察

**231 的 ARM 加速启动故障已经修复。** 三个新 QB 的 x86_64、aarch64 与 armv7l 包构建均通过，无失败、无依赖无法解析项。此前失败的 `brotli`、`coreclr`、`tensorflow2` 均通过。两个 Base 的 ARM 打包 worker 都安装了修复版 patchelf `0.16.1-2.1`（`3839c407`），四份加速 clang 均通过 `host_verify.py audit-accel`。无需触发 A/B 类故障停止条件。 [Toolchain 1258155](https://quickbuild.tizen.org/build/1258155) · [Dev 1258156](https://quickbuild.tizen.org/build/1258156) · [Chromium 验证 1258160](https://quickbuild.tizen.org/build/1258160) · [Base 与 PHDR 收据](../../tools/bolt/results/task233/base-package-phdr-audits.json)

**QB 墙钟的全体配对几何平均比观察到 0.830–0.923（新／常规）。** 4,460 个同源码成功配对已取到时长，编译器日志已核对 4,460 对。两项 Unified 对照均为 PGO+BOLT 对仅 BOLT，该观察包含 worker 和构建根差异。Toolchain 各架构 GCC 对照只有 4–4 个，Dev 各架构 Clang 对照只有 3–4 个，校正对少量包很敏感。Chromium 的两个 QB 源码提交不同，分别报告实测墙钟，不纳入同源码配对。 [逐包配对](../../tools/bolt/results/task233/paired-workers.tsv) · [Chromium 核对](#chromium-单独核对)

## 修复验证

| 新 QB | 实际 Base 快照 | x86_64 | aarch64 | armv7l |
| --- | --- | ---: | ---: | ---: |
| 1258155 | Base-Toolchain `20261214.053108` | 991 / 0 / 0 | 1,023 / 0 / 0 | 1,006 / 0 / 0 |
| 1258156 | Base-Dev `20261214.053025` | 991 / 0 / 0 | 1,023 / 0 / 0 | 1,006 / 0 / 0 |
| 1258160 | Base-Dev `20261214.053025` | 991 / 0 / 0 | 1,023 / 0 / 0 | 1,006 / 0 / 0 |

各格为成功、失败、依赖无法解析。未产生 riscv64 的 GBS worker 结果。1258155 恢复了 1256770 的 146/142 个直接失败和 616/597 个依赖扩展失败（aarch64/armv7l）。1258156 和 1258160 均恢复了 1256775 的两架构各两个直接失败和各 22 个依赖扩展失败。两组常规 Unified 对照的成功包清单与各自新组一致。Chromium 验证采用更新后的常规对照 1243724。原编号 1249656 是 Tizen-Base 快照任务，保留在输入清单中供核对。 [状态计数](../../tools/bolt/results/task233/qb-status-counts.tsv) · [逐包状态转移](../../tools/bolt/results/task233/qb-package-status.tsv)

1258155 和 1258156 的两个 ARM worker 都装入 0.4-1.2 系列 clang-accel 与 qemu-accel。两个 Base 的四个加速打包日志都显示 patchelf `0.16.1-2.1`，RPM 的 VCS 字段确认为修复提交。四份加速 clang 的 `PT_PHDR` 均为 `0x7a00000` 并与覆盖它的 LOAD 映射一致。新 QB 的 GBS 报告没有失败包，因此没有剩余首错需要归入 A–E。 [打包工具、校验输出](../../tools/bolt/results/task233/base-package-phdr-audits.json) · [关键包 worker 摘录](../../tools/bolt/results/task233/worker-verification.json) · [patchelf 修复](https://review.tizen.org/gerrit/c/platform/upstream/patchelf/+/364303)

## QB 时间观察

Toolchain 为 clang 22.1.8-1.8 对 22.1.8-1.7。Dev 为 22.1.8-1.9 对 22.1.8-2.1。两个常规 Base 的 x86_64 clang VCS 均为 `de305f2c`，ELF 含 `.bolt.org.text`，对应仅 BOLT。两个新 Base 的 VCS 均为 `67192b4e`。新 x86_64 clang-22 ELF 的 SHA256 如下，RPM 文件的 SHA256 和旧对照的 ELF SHA256 也保存在收据中。Dev 的常规 Base 仓库公开路径已移除，核对的是从该快照保留并与当时 primary metadata 摘要匹配的同一 RPM。 [Clang 身份与 ELF 节](../../tools/bolt/results/task233/clang-identities.json) [常规 Unified 配对中同源码 Chromium 的日志](../../tools/bolt/results/task233/same-source-chromium-worker-lines.json) [常规 QB worker 安装清单与命令](../../tools/bolt/results/task233/control-toolchain-worker-lines.json)

| 新 Base | clang 版本 | clang-22 SHA256 |
| --- | --- | --- |
| Toolchain | 22.1.8-1.8 | `3802c675e46f81f175cc85fc5af5fc6d0192e7227baf39a3f4fb3dc15f47898e` |
| Dev | 22.1.8-1.9 | `be80264cbefde5ec14e6c765683e8a245c0ab4e5a64d241529976b251fe83857` |

配对要求同一架构、双方 GBS 成功，包名能唯一定位源码仓库，提交相同，profile 版本与 GBS worker 名对应。1254169 与 1258155 使用的发布源码 manifest 逐字节一致。1243724 的公开成果目录已移除，使用该 QB controller 的 `BUILD_PKG_LIST` 加本次 revision 覆盖校对来源。时长来自 QB Build Profiling 的 worker start/end，读取到原始 worker 日志时按其首尾时间戳复核。每个 worker 的主机名和两边时长保存在 TSV。没有唯一源码映射的 1,482 个条目、revision 不同的 87 个条目、缺少正时长的 9 个条目及版本核对不一致的 2 个条目均排除。 [匹配与排除](../../tools/bolt/results/task233/pair-exclusions.tsv) · [计时交叉核对](../../tools/bolt/results/task233/profiling-wall-check.tsv)

按两边可见 C/C++ 编译命令与构建系统明确记录的编译器分组。两边都明确用 Clang 或都明确用 GCC 才进入对应组。合用、两边不同、以及日志不足以判断的归为同一组。Clang 调用占比以日志中识别为 Clang 或 GCC 的 C/C++ 编译调用为分母，无法归属的 `cc`／`c++` 命令另计。静默规则或只输出对象名的日志并不提供完整调用数。

### 全体同源码配对

比值是新／常规，低于 1 代表新工况墙钟较短。95% CI 用 5,000 次按包重抽样，固定随机种子。该区间只描述此批配对包的分布，未消除 worker 分配与其他环境差异。

| 新 QB | 架构 | 配对数 | 几何平均 [95% CI] | 中位数 [95% CI] |
| --- | --- | ---: | ---: | ---: |
| 1258155 | aarch64 | 767 | 0.8416 [0.8059, 0.8790] | 0.8750 [0.8462, 0.9001] |
| 1258155 | armv7l | 757 | 0.9230 [0.8835, 0.9644] | 0.9496 [0.9192, 0.9681] |
| 1258155 | x86_64 | 751 | 0.8389 [0.7991, 0.8791] | 0.8497 [0.8214, 0.8824] |
| 1258156 | aarch64 | 736 | 0.8513 [0.8206, 0.8844] | 0.8748 [0.8470, 0.9047] |
| 1258156 | armv7l | 727 | 0.8557 [0.8227, 0.8884] | 0.8857 [0.8723, 0.9133] |
| 1258156 | x86_64 | 722 | 0.8298 [0.7986, 0.8630] | 0.8492 [0.8182, 0.8755] |

### 按编译器分组

| 新 QB | 架构 | 编译器 | 包数 | 几何平均 [95% CI] | 中位数 [95% CI] |
| --- | --- | --- | ---: | ---: | ---: |
| 1258155 | aarch64 | Clang | 427 | 0.8600 [0.8152, 0.9076] | 0.8802 [0.8352, 0.9143] |
| 1258155 | aarch64 | GCC | 4 | 0.8041 [0.6746, 0.9044] | 0.8672 [0.6128, 0.9087] |
| 1258155 | aarch64 | 混合或未能判断 | 336 | 0.8193 [0.7613, 0.8814] | 0.8628 [0.8403, 0.9091] |
| 1258155 | armv7l | Clang | 423 | 0.9523 [0.9002, 1.0056] | 0.9568 [0.9375, 0.9783] |
| 1258155 | armv7l | GCC | 4 | 0.7457 [0.6537, 0.8449] | 0.7614 [0.6084, 0.8803] |
| 1258155 | armv7l | 混合或未能判断 | 330 | 0.8891 [0.8257, 0.9556] | 0.9209 [0.8821, 0.9715] |
| 1258155 | x86_64 | Clang | 418 | 0.8840 [0.8334, 0.9342] | 0.8974 [0.8527, 0.9388] |
| 1258155 | x86_64 | GCC | 4 | 0.7320 [0.6369, 0.8184] | 0.7529 [0.5967, 0.8497] |
| 1258155 | x86_64 | 混合或未能判断 | 329 | 0.7862 [0.7274, 0.8494] | 0.8000 [0.7727, 0.8400] |
| 1258156 | aarch64 | Clang | 3 | 0.9440 [0.8393, 1.0198] | 0.9828 [0.8393, 1.0198] |
| 1258156 | aarch64 | GCC | 367 | 0.8880 [0.8497, 0.9297] | 0.8880 [0.8502, 0.9231] |
| 1258156 | aarch64 | 混合或未能判断 | 366 | 0.8153 [0.7694, 0.8647] | 0.8681 [0.8099, 0.9077] |
| 1258156 | armv7l | Clang | 3 | 0.8434 [0.7471, 0.9905] | 0.8108 [0.7471, 0.9905] |
| 1258156 | armv7l | GCC | 367 | 0.9340 [0.8944, 0.9773] | 0.9298 [0.8864, 0.9754] |
| 1258156 | armv7l | 混合或未能判断 | 357 | 0.7821 [0.7357, 0.8317] | 0.8542 [0.8177, 0.8878] |
| 1258156 | x86_64 | Clang | 4 | 0.8568 [0.7311, 0.9889] | 0.8955 [0.6667, 1.0140] |
| 1258156 | x86_64 | GCC | 360 | 0.8839 [0.8465, 0.9219] | 0.8782 [0.8467, 0.9167] |
| 1258156 | x86_64 | 混合或未能判断 | 358 | 0.7786 [0.7303, 0.8318] | 0.8046 [0.7600, 0.8526] |

### GCC 校正

对同一工程和架构，用 Clang 组几何平均比除以 GCC 组几何平均比。两组独立按包重抽样计算区间。样本极少时，重抽样区间不能代表该组在不同 worker 上的波动。缺少任一组时不计算，也不借用另一工程的 GCC 结果。GCC 组只能提供环境差异的粗略参照。依赖、作业调度、缓存和 I/O 的影响会随包而不同；两次快照也可能改变了 GCC、链接器和其他依赖。

| 新 QB | 架构 | Clang／GCC 校正后几何平均 [95% CI] | 中位数比 [95% CI] |
| --- | --- | ---: | ---: |
| 1258155 | aarch64 | 1.0694 [0.9338, 1.2854] | 1.0149 [0.9365, 1.4364] |
| 1258155 | armv7l | 1.2770 [1.1053, 1.4822] | 1.2566 [1.0844, 1.5706] |
| 1258155 | x86_64 | 1.2076 [1.0622, 1.3956] | 1.1919 [1.0517, 1.5129] |
| 1258156 | aarch64 | 1.0631 [0.9482, 1.1667] | 1.1068 [0.9221, 1.1867] |
| 1258156 | armv7l | 0.9031 [0.7958, 1.0548] | 0.8720 [0.7811, 1.0976] |
| 1258156 | x86_64 | 0.9693 [0.8174, 1.1300] | 1.0196 [0.7586, 1.1603] |

QB 总时长仅供参考。1258155 为 5:55:45，1254169 为 5:55:42；1258156 为 6:41:33，1243724 为 6:30:08；1258160 为 6:47:06。QB 整体包含调度、镜像和构建图关键路径，因此可与逐包比值方向不同。230 的受控整包对比相对未优化组观察到 CPU 减少 12.2%、墙钟减少 3.5%。230 以仅 BOLT 为对照时，PGO+BOLT 的 CPU 时间再减少约 1.3%，墙钟区间跨过 1。本次 QB 对照也是仅 BOLT，双方 LLVM 源码提交、Base 快照和 worker 工况均有差异；原始墙钟差距不能归因于 PGO。 [230 的受控测试](230_weekend.md) · [QB 输入和总时长](../../tools/bolt/results/task233/qb-inputs.json) · [统计 JSON](../../tools/bolt/results/task233/paired-statistics.json)

## Chromium 单独核对

1258160 构建 `93b0402cf7960845e1696727c4f23e8eee712a6f`，1243724 构建 `ddd1009452ea79f932dc850582fdaa3e9980effb`。虽然包版本都显示 `1.1.144-1`，源码提交不同，按同源码规则不计算两次的性能比。1243724 的 GN 配置在三架构均为 `is_clang=true`，并实际调度 C++ 对象编译。它的两个 ARM 日志记录了 qemu-accel 和目标架构 clang，但没有 clang-accel 的安装记录或实际编译器绝对路径，无法确认当时的 Clang 进程是否走加速路径。1258160 的 x86_64 直接调用 `/usr/bin/clang++`，两个 ARM 直接调用 `/emul/usr/bin/clang++`，确认使用了 clang-accel。[源码、worker、GN 与编译日志摘录](../../tools/bolt/results/task233/chromium-observation.json)

| 架构 | 1258160 墙钟 | 1258160 Worker | 1243724 墙钟 | 1243724 Worker |
| --- | ---: | --- | ---: | --- |
| x86_64 | 9,381 s（2:36:21） | `ip-192-168-56-205` | 8,364 s（2:19:24） | `ip-192-168-56-223` |
| aarch64 | 9,994 s（2:46:34） | `ip-192-168-56-88` | 9,173 s（2:32:53） | `ip-192-168-56-27` |
| armv7l | 9,688 s（2:41:28） | `ip-192-168-56-27` | 8,985 s（2:29:45） | `ip-192-168-56-96` |

各时长由 worker 日志首尾 UTC 时间戳相减，并与 QB Profiling duration 交叉核对。按同架构比较，worker 主机名均不同，无法确认机器与负载可比。每个架构只有各一次构建。以上是实际时长，不能归因于编译器优化。

## 给 HQ 的英文回复草稿

The Unified rebuilds passed on x86_64, aarch64, and armv7l after Base-Toolchain and Base-Dev rebuilt the ARM acceleration packages with the fixed patchelf.

- Unified-Toolchain https://quickbuild.tizen.org/build/1258155
- Unified-Dev https://quickbuild.tizen.org/build/1258156
- Unified-Dev with Chromium https://quickbuild.tizen.org/build/1258160

Both ARM acceleration packages from each Base have valid program-header mappings. The previously affected brotli, coreclr, and tensorflow2 builds passed. The package reports show no remaining build failures or unresolved dependencies.

A qemu-accel patch is ready for review. It checks the program-header address after rewriting the interpreter and fails packaging if the address disagrees with the LOAD mapping.
