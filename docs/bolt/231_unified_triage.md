# 231 · Unified 构建失败诊断

**365211 的 PGO+BOLT clang 暴露了 ARM 加速包里的旧 patchelf 缺陷，属于 B 类启动失败。** 两个 Base 快照发布的原始 x86_64 clang 程序头映射正确，经过旧 patchelf 打包的四份 ARM 加速 clang 都把 `PT_PHDR` 从应有的 `0x40` 写成了 `0x200040`。Unified-Toolchain 有 **146 个 aarch64、142 个 armv7l** 包构建失败，Unified-Dev 两个 ARM 架构各有 **2 个**（`coreclr`、`tensorflow2`）。另有 **616/597** 和 **22/22** 项依赖无法解析，分别计数。两个 Unified 的 x86_64 均通过。修复路径是在两个 Base 工程实际用于打包的仓库中纳入已合入的 patchelf 364303，用同一个 LLVM 提交重新打包两种 ARM 加速包，再让 Unified 引用更新后的 Base。[Unified-Toolchain QB](https://quickbuild.tizen.org/build/1256770) · [Unified-Dev QB](https://quickbuild.tizen.org/build/1256775) · [patchelf 364303](https://review.tizen.org/gerrit/c/platform/upstream/patchelf/+/364303) · [RPM 与 ELF 核对](../../tools/bolt/results/task231/elf-identities.json)

## 1. 实际构建输入

QB 1256259 的项目是 **Tizen-Base SBS**。1256770 实际引用的 Base-Toolchain 由 **QB 1256651** 发布。两个实际 Base 的 QB 参数、发布 manifest 和 x86_64 `clang` RPM 的 VCS 字段均指向 365211 PS2 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`。1256259 也用了这个提交，可以作为包含 patchelf 修复的补充对照。[QB 原始参数](../../tools/bolt/results/task231/qb-inputs.json) · [仓库与 RPM 身份](../../tools/bolt/results/task231/base-repository-evidence.json) · [365211](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2)

| QB | 项目 | Profile URL 的快照 | Base URL 的快照 | 发布 ID 或 LLVM release |
| --- | --- | --- | --- | --- |
| [1256770](https://quickbuild.tizen.org/build/1256770) | Unified-Toolchain | [Unified-Toolchain 20261201.022643](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Unified-Toolchain/tizen-unified-toolchain_20261201.022643/) | [Base-Toolchain 20261212.044628](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261212.044628/) | Unified 20261212.115916 |
| [1256775](https://quickbuild.tizen.org/build/1256775) | Unified-Dev | [Unified-Dev 20261127.020800](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Unified-Dev/tizen-unified-dev_20261127.020800/) | [Base-Dev 20261212.044605](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261212.044605/) | Unified 20261212.120046 |
| [1256651](https://quickbuild.tizen.org/build/1256651) | Base-Toolchain | Base-Toolchain 20261127.122133 | Base-Toolchain `reference` | 20261212.044628，`22.1.8-3.1` |
| [1256650](https://quickbuild.tizen.org/build/1256650) | Base-Dev | Base-Dev 20261126.002655 | Base-Dev 20261030.061217 | 20261212.044605，`22.1.8-2.1` |
| [1256259](https://quickbuild.tizen.org/build/1256259) | Tizen-Base SBS | Tizen-Base 20261205.142324 | Base-Toolchain 20261030.061318 | 20261211.090641，`22.1.8-10.1` |

三个 Base 的 LLVM release 各自在 x86_64、aarch64、armv7l 一致。两个 Unified 的 QB 都是 Full，`Build Package List` 均为 `null`。按发布 manifest 对比 Profile，Dev 源仓库清单无变化，Toolchain 有 36 个条目未出现在本次发布 manifest 中，双方共有仓库的 revision 未变。这 36 条是 manifest 清单差异，没有把它们推定为显式覆盖。ARM worker 日志明确从相应 Base 快照取加速包，见第 3 节。[QB 原始参数](../../tools/bolt/results/task231/qb-inputs.json) · [Unified manifest 差异](../../tools/bolt/results/task231/unified-source-deltas.tsv)

以合入前 Unified 自己使用的 Base 快照作比较，Base-Toolchain `20261210.081010` 和 Base-Dev `20261210.081126` 的 LLVM 都是 `eb27e4ff1185b8b7e519552ca86c5a4c01dc93e9`。各自的 Base manifest **只有 LLVM 源仓库更新**。按 RPM 名称和架构比较，Toolchain 有 781 项 NEVR 差异，Dev 有 761 项，包括全量重建后的 release 变化。Tizen-Base SBS 与其 Profile 对比有 763 项 NEVR 差异，源仓库仍只有 LLVM 更新。完整列表包含新旧 release、架构及新增或移除项。[Base 源码清单差异](../../tools/bolt/results/task231/base-source-deltas.tsv) · [全部 RPM 版本差异](../../tools/bolt/results/task231/base-rpm-nevr-deltas.tsv)

| 组件 | Base-Toolchain 合入前 → 1256651 | Base-Dev 合入前 → 1256650 |
| --- | --- | --- |
| x86_64 LLVM / Clang，lld 同源 | `22.1.8-1.7` → `22.1.8-3.1` | `22.1.8-1.8` → `22.1.8-2.1` |
| 两种 ARM 的 clang-accel / qemu-accel | `0.4-1.1` → `0.4-2.3`，均为 `d1efa2a6` | `0.4-1.1` → `0.4-2.2`，均为 `d1efa2a6` |
| x86_64 patchelf | `0.16.1-1.8` → `0.16.1-1.13`，均为 `c3c65fdd` | `0.16.1-1.9` → `0.16.1-1.12`，均为 `c3c65fdd` |
| x86_64 binutils | `2.43-1.9` → `2.43-1.17`，均为 `518d2e00` | `2.43-1.9` → `2.43-1.14`，均为 `518d2e00` |
| keyutils 源提交 | 均为 `0a9e4351` | 均为 `16e6e0a9` |

只读查询时，LLVM `tizen_base` 的 head 仍为 `67192b4e`，binutils 仍为 `518d2e00`。patchelf 的 head 已是 364303 `3839c407`，qemu-accel 的 head 已是 363448 `a4cfdb4d`（工具依赖改用 toybox）。两个 Unified 实际使用的 Base manifest 都仍锁定 patchelf `c3c65fdd` 和 qemu-accel `d1efa2a6`。[Gerrit 只读查询](../../tools/bolt/results/task231/gerrit-readonly.json) · [qemu-accel 363448](https://review.tizen.org/gerrit/c/platform/upstream/qemu-accel/+/363448)

两个新 Base 的 LLVM worker 实际选中 T / D，均传入 `--llvm-version 22.1.8` 并成功完成 CMake。两次 Ninja 门禁均为零违规，BOLT、strip、运行时审计均通过。Toolchain 的归档转换发生一次 8 GiB 串行重试并通过，Dev 没有重试行。[Base LLVM 与加速包日志证据](../../tools/bolt/results/task231/base-build-log-evidence.json)

| Base | Ninja 两次耗时（300 秒预算） | BOLT N/M/S/U/Q | R | S/N |
| --- | --- | --- | --- | --- |
| 1256651（T） | 54.630 / 67.890 s | 19654 / 164410 / 1 / 1 / 600 | 0.010176% | 0.005088% |
| 1256650（D） | 44.016 / 43.086 s | 19655 / 164410 / 0 / 1 / 601 | 0.005088% | 0% |

## 2. 失败、阻塞和旧 Base 对照

下表每格依次为成功、失败、依赖无法解析、排除。Unified 的原始报告将未能解析依赖的包列为 `Expansion Error`，未提供单独的 `blocked` 状态。逐包原始依赖原因和排除项见 TSV。三个 Base 报告在这三个架构上没有失败或未解析包。QB 未提供 riscv64 的 GBS 包矩阵。[逐包 GBS 清单](../../tools/bolt/results/task231/gbs-package-status.tsv) · [计数与原始报告地址](../../tools/bolt/results/task231/gbs-summary.json)

| QB | x86_64 | aarch64 | armv7l |
| --- | ---: | ---: | ---: |
| 1256770 Unified-Toolchain | 991 / 0 / 0 / 0 | 261 / 146 / 616 / 0 | 267 / 142 / 597 / 0 |
| 1256775 Unified-Dev | 991 / 0 / 0 / 0 | 999 / 2 / 22 / 0 | 982 / 2 / 22 / 0 |
| 1256651 Base-Toolchain | 264 / 0 / 0 / 1 | 259 / 0 / 0 / 6 | 258 / 0 / 0 / 7 |
| 1256650 Base-Dev | 264 / 0 / 0 / 1 | 259 / 0 / 0 / 6 | 258 / 0 / 0 / 7 |
| 1256259 Tizen-Base SBS | 263 / 0 / 0 / 1 | 258 / 0 / 0 / 6 | 257 / 0 / 0 / 7 |

**B 类覆盖 292 条失败记录、148 个不同包名。** 其中 158 条在首个失败附近记录了编译进程信号或返回码，134 条报告编译器识别、版本读取或编译探针失败，可以结合它们共同安装的损坏加速包诊断。aarch64 的 `u-boot-rpi4` 和 `u-boot-amlogic` 在 GBS 中是两条包记录，共用一个失败 worker。未找到可以独立归为 A（Clang/lld 编译器内部崩溃）、C（lld 链接错误）、D（诊断或行为变化）或 E（与工具链无关的直接构建错误）的新失败。依赖扩展错误另计；例如 Unified-Dev 的 `coreprofiler` 明确缺少 `coreclr-devel`，未把所有依赖项都算作直接崩溃。没有发现 A 类的复现输入，因此未运行六变体的单文件编译。[292 条首错、行号和源日志](../../tools/bolt/results/task231/worker-first-errors.tsv) · [逐条日志原文、上下文与摘要](../../tools/bolt/results/task231/worker-first-errors.json)

Unified-Toolchain 的 `brotli` 在 CMake 最小 C 编译探针失败。以下是 aarch64 日志第 524、526 行。[brotli 原始日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Unified-Toolchain/tizen-unified-toolchain_20261212.115916/builddata/buildlogs/standard/aarch64/failed/brotli.buildlog.txt)

```text
[  477s]     Building C object CMakeFiles/cmTC_bc148.dir/testCCompiler.c.o
[  477s]     gmake[1]: *** [CMakeFiles/cmTC_bc148.dir/build.make:81: CMakeFiles/cmTC_bc148.dir/testCCompiler.c.o] Segmentation fault (core dumped)
```

Unified-Dev 的 `coreclr` 在读取 clang 版本时失败，两架构原文相同。另一个失败包 `tensorflow2` 在 CMake 最小 C 探针上分别以 `[code=267]` 结束，未进入 TensorFlow 源码编译。作为对照，Unified-Dev 的两个 ARM `brotli` worker 均使用 GNU 14.2.0 并通过。[coreclr aarch64 日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Unified-Dev/tizen-unified-dev_20261212.120046/builddata/buildlogs/standard/aarch64/failed/coreclr.buildlog.txt) · [tensorflow2 aarch64 日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Unified-Dev/tizen-unified-dev_20261212.120046/builddata/buildlogs/standard/aarch64/failed/tensorflow2.buildlog.txt) · [Dev brotli 成功对照](../../tools/bolt/results/task231/prior-failures-and-dev-control.json)

```text
[  893s]   Error: /bin/clang-22 -dumpversion didn't provide a version
[  252s]     FAILED: [code=267] CMakeFiles/cmTC_08914.dir/testCCompiler.c.o
```

旧 Base 对照采用合入前启动的正式 Unified 构建。逐包比较使用公开 `succeeded/`、`failed/` 索引；没有公开 worker 条目的包保留为未知。原始公开索引没有单列旧构建的 blocked 或 unresolvable 名单。[旧 Unified-Toolchain build.xml](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Unified-Toolchain/tizen-unified-toolchain_20261211.061012/build.xml) · [旧 Unified-Dev build.xml](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Unified-Dev/tizen-unified-dev_20261211.060909/build.xml) · [旧构建逐包索引](../../tools/bolt/results/task231/prior-public-worker-index.json) · [旧失败首错原文](../../tools/bolt/results/task231/prior-failures-and-dev-control.json)

| 当前工程 / 架构 | 当前失败中旧构建成功 | 旧构建无公开状态 | 已有失败的本次状态 |
| --- | ---: | ---: | --- |
| Toolchain x86_64 | 0 | 0 | `platform-extension` 旧报重复 `open64`，本次成功 |
| Toolchain aarch64 | 142 | 4 | `isu` 旧报单测 mock 错误，本次进入依赖无法解析 |
| Toolchain armv7l | 138 | 4 | 旧架构结果成功 |
| Dev x86_64 | 0 | 0 | 旧架构结果成功 |
| Dev aarch64 | 2 | 0 | `coreprofiler` 旧报 LLVMgold.so 无法加载，本次缺 `coreclr-devel` |
| Dev armv7l | 2 | 0 | `coreprofiler` 旧报 LLVMgold.so 的 ELF class 不匹配，本次缺 `coreclr-devel` |

## 3. ARM 加速包来源、布局与修复

Unified-Toolchain 使用 Base-Toolchain 1256651 的 `clang-accel-x86_64-{aarch64,armv7l}` 和 `qemu-accel-x86_64-{aarch64,armv7l}`，均为 `0.4-2.3`。两个加速打包 worker 在 x86_64 实际安装的是 patchelf **0.16.1-1.13**。Unified-Dev 使用 Base-Dev 1256650 的同一组加速包，均为 `0.4-2.2`，打包时安装的是 patchelf **0.16.1-1.12**。例如 Dev 的 `coreclr` worker 自己安装的 ARM patchelf 分别为 0.16.1-1.9 和 0.16.1-1.11；它们出现在 .NET 工具的处理步骤，失败的 clang 已经随 Base 加速包安装。[Toolchain ARM worker 依赖](../../tools/bolt/results/task231/1256770-worker-dependencies.json) · [Dev ARM worker 依赖](../../tools/bolt/results/task231/1256775-worker-dependencies.json) · [加速打包 worker 原文](../../tools/bolt/results/task231/base-build-log-evidence.json) · [打包工具 RPM 的 VCS 与摘要](../../tools/bolt/results/task231/patchelf-rpm-identities.json)

同一 `qemu-accel` 源提交的 spec 在复制原二进制之后，对副本执行 `patchelf --set-interpreter /emul/usr/lib64/ld-linux-x86-64.so.2`。364303 修正 PIE 重写后程序头地址的计算。1244197 的两个 ARM worker 从编译器配置探针开始失败，用旧工具复演得到同样错误的 PHDR 映射和启动退出 139。这次直接从成果 RPM 提取产物，按 `LOAD.p_vaddr + e_phoff − LOAD.p_offset` 计算程序头在内存中的地址，核对了同一故障。RPM 的 SHA256 与仓库 primary metadata 一致，ELF 摘要和 `readelf` 全文随证据保存。[打包 spec 第 415–430 行](../../tools/bolt/results/task178/qb-qemu-accel-aarch64.spec.txt#L415) · [1244197 的 ARM 首错](177_qb_toolchain.md) · [旧工具复演证据](178_accel_compat.md) · [364303](https://review.tizen.org/gerrit/c/platform/upstream/patchelf/+/364303) · [本次 RPM 和 ELF 证据](../../tools/bolt/results/task231/elf-identities.json)

| 实际产物 | `e_phoff` | `PT_PHDR.p_vaddr` | 覆盖它的 LOAD 映射 | 结果 |
| --- | ---: | ---: | ---: | --- |
| 1256651 原始 x86_64 clang | `0x7800000` | `0x7a00000` | `0x7a00000` | 一致 |
| 1256650 原始 x86_64 clang | `0x7800000` | `0x7a00000` | `0x7a00000` | 一致 |
| 1256651 的两种 ARM 加速 clang | `0x40` | `0x200040` | `0x40` | 偏移 2 MiB |
| 1256650 的两种 ARM 加速 clang | `0x40` | `0x200040` | `0x40` | 偏移 2 MiB |
| 1255391 aarch64 加速 clang，patchelf 0.16.1-2.2 | `0x7800000` | `0x7a00000` | `0x7a00000` | 一致 |
| 1256259 aarch64 加速 clang，patchelf 0.16.1-3.6 | `0x7800000` | `0x7a00000` | `0x7a00000` | 一致 |

1255391 是另一份历史对照。其 Base-Dev worker 使用带同一修复的 patchelf 0.16.1-2.2，沿用 `d1efa2a6` 的打包源码。提取出的 aarch64 加速 clang 的 PHDR 映射正确，三个架构及下游检查通过。下一次 Base 重打包时应核对 x86_64 打包 worker **实际装入**的 patchelf 含 364303，并核对两种 `clang-accel` 成品的 PHDR 映射。Unified 在更新两个 Base URL 后，可先用两种 ARM wrapper 各试一次 `clang --version` 和最小 C 编译，再检查 `brotli`、`coreclr`、`tensorflow2` 及其依赖项。此排查未触发重建。[1255391 QB](https://quickbuild.tizen.org/build/1255391) · [1255391 审计](222_night.md) · [实际打包日志](../../tools/bolt/results/task231/base-build-log-evidence.json)

## 给 HQ 的英文回复草稿

```text
The latest LLVM merge exposed a known patchelf defect in the ARM compiler acceleration packages. The original x86_64 clang binaries have valid program headers. In the acceleration packages for both aarch64 and armv7l, the older patchelf writes PT_PHDR as 0x200040, while the load segment maps the header table at 0x40. Clang then fails to start, even in compiler version and minimal compile checks.

Unified-Toolchain reported 146 failed packages on aarch64 and 142 on armv7l: https://quickbuild.tizen.org/build/1256770
Unified-Dev reported two failed packages on each ARM architecture, coreclr and tensorflow2: https://quickbuild.tizen.org/build/1256775
x86_64 passed in both builds.

The fix is to rebuild both ARM clang acceleration packages in Base-Toolchain and Base-Dev with the merged patchelf fix, then use those Base snapshots for Unified. A Tizen-Base build with the same LLVM commit and the fixed patchelf produced valid acceleration package headers: https://quickbuild.tizen.org/build/1256259
```
