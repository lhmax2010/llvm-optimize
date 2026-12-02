# Gerrit 363570 对批次 2 PGO/BOLT profile 的影响

**结论 A。沿用批次 2 的普通编译参数时，363570 PS3 不要求重新生成 T 或 D 的 PGO/BOLT profile。** 普通 `-O2` 的 advisor 默认值未变，T 的 23 项训练未启用 ML advisor，现有 T profdata 中两组模型包装函数的计数均为 0。产品门禁严格校验的是 profile 文件，clang 的训练身份只记录，不绑定新产物。按现有数据预计 BOLT 仍能通过 5% 门禁，尚无 PS3 产物可给出实测值。D 可在合入前继续生成，合入后用最终构建重验门禁。若 D 正式改用 `official` 或 `custom` release inliner，应在合入后用对应参数重新采集，因为那是另一套编译工作负载。 [363570 PS3](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363570/3) · [既有 T 配置与 G5–G8 证据](166_g_chain.md)

## 363570 身份与完整改动范围

只读 Gerrit SSH 查询显示，`platform/upstream/llvm` 的 363570 标题是 *llvm: combine official and custom MLGO inliner models*，目标 `tizen_base`，状态 **NEW**。最新为 PS3。核对时 `tizen_base` 仍指向 361624 PS7。日期为 PST。 [Gerrit 363570](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363570) · [184 号基线核对](184_llvm_base_check.md)

| Patch set | 上传时间 | 提交 | 父提交 |
| --- | --- | --- | --- |
| [PS1](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363570/1) | 2026-11-25 23:46:51 | `698311f97c42397bc11fe4f55eb9d2a8eeb28f99` | `f346dd75e87de324dc2abe61454ca1c49969d12d` |
| [PS2](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363570/2) | 2026-12-01 23:45:53 | `660f674c17935bb7895ddf120a11fbc4ff754ca3` | `de305f2c4de2721c7aeb5a677cd0ee32c3be505c` |
| [PS3](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363570/3) | 2026-12-02 00:28:29 | `6ab323adf088581eec9e557a69078475ce327f49` | `de305f2c4de2721c7aeb5a677cd0ee32c3be505c` |

公开快照 `20261201.012629` 的 LLVM 22.1.8-3.1 对应 `3bf2e511e562a4b434ebe0cfffc84fb694c897f5`，即 **363353 PS2**（*lld: default to RELR for compatible ARM DSOs*）。其父为 362074 PS1 的 `2c661e1c…`，评审内容是 ARM DSO 的 RELR 链接策略。363570 PS3 的父为 361624 PS7，实际 diff 仅在打包树，两者是不同的变更。 [快照 manifest 第 113 行](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/manifest/tizen-base-toolchain_20261201.012629_standard.xml) · [363353 PS2](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363353/2)

PS3 相对 PS7 的完整 diffstat 如下。关闭 rename 推断，以免按相似度把不同架构的压缩包配成一对。`llvm.spec` 为 +75/−28，其[完整 diff](#附录一--ps3-的完整-spec-diff)见附录。

```text
 packaging/llvm.spec                    | 103 +++++++++++++++++-------
 packaging/mlgo-input-checksums.json    |  35 +++++++++
 packaging/mlgo_aarch_model.tar.gz      | Bin 30461764 -> 0 bytes
 packaging/mlgo_arm_model.tar.gz        | Bin 28477748 -> 0 bytes
 packaging/mlgo_inliner_aarch64.tar.gz  | Bin 0 -> 205656 bytes
 packaging/mlgo_inliner_armv7l.tar.gz   | Bin 0 -> 209306 bytes
 packaging/mlgo_inliner_x86_64.tar.gz   | Bin 0 -> 205119 bytes
 packaging/mlgo_regalloc_aarch64.tar.gz | Bin 0 -> 42937 bytes
 packaging/mlgo_regalloc_armv7l.tar.gz  | Bin 0 -> 45145 bytes
 packaging/mlgo_regalloc_x86_64.tar.gz  | Bin 0 -> 43768 bytes
 packaging/mlgo_runtime_aarch64.tar.gz  | Bin 0 -> 22645521 bytes
 packaging/mlgo_runtime_armv7l.tar.gz   | Bin 0 -> 22616674 bytes
 packaging/mlgo_runtime_x86_64.tar.gz   | Bin 0 -> 22827090 bytes
 packaging/mlgo_x86_model.tar.gz        | Bin 28652731 -> 0 bytes
 packaging/verify-mlgo-inputs.py        | 140 +++++++++++++++++++++++++++++++++
 15 files changed, 250 insertions(+), 28 deletions(-)
```

## 模型与构建路径

- **Inliner。** 旧模型只含官方策略。新 `InlinerSizeModel.h/.o` 是 TensorFlow AOT 的组合模型，包含 `official` 和基于 linux-rpi 训练的 `custom`，新接口有 `model_selector` 张量。
- **寄存器分配。** 更新的是 eviction。PS3 提交说明和 `MANIFEST-regalloc.json` 均指向原来的 `official_regalloc.zip`，用 TF 2.18.0 重新 AOT 后，`RegAllocEvictModel.h/.o` 都改了。模型包中没有 priority 模型，priority advisor 的源码和默认行为无差异。
- **格式与运行时。** 从 TF 2.15.1 升到 2.18.0，打包的是生成的 C++ 头、目标架构的 ELF relocatable `.o`、预编译的 XLA PIC `.a`、sysroot 头和生成清单。三个架构的五个嵌入运行时 `.o` 的 SHA256 均改变。发布包不在 GBS 内运行 TensorFlow Python AOT。 [PS3 说明和文件](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363570/3) · [LLVM MLGO AOT 说明](https://llvm.org/docs/MLGO.html)

| 架构 | 原合包压缩 B | 新 inliner / eviction / runtime 压缩 B | 新合计及变化 B | Inliner .h / .o，旧 → 新 B | Eviction .h / .o，旧 → 新 B |
| --- | ---: | ---: | ---: | --- | --- |
| x86_64 | 28,652,731 | 205,119 / 43,768 / 22,827,090 | 23,075,977，−5,576,754 | 76,859 / 376,928 → 92,534 / 536,736 | 48,825 / 80,792 → 48,593 / 82,112 |
| aarch64 | 30,461,764 | 205,656 / 42,937 / 22,645,521 | 22,894,114，−7,567,650 | 76,664 / 374,272 → 92,534 / 534,592 | 48,645 / 75,984 → 48,593 / 76,960 |
| armv7l | 28,477,748 | 209,306 / 45,145 / 22,616,674 | 22,871,125，−5,606,623 | 76,664 / 379,060 → 92,534 / 541,408 | 48,825 / 82,352 → 48,593 / 82,124 |

`llvm.spec` 的 `%bcond_without mlgo` 保持默认嵌入。原 Source1002–1004 改为三架构 inliner，新增 Source1006–1008 eviction、Source1009–1011 runtime、Source1029 验证脚本和 Source1030 校验清单。Source1005 和批次 2 的 Source1200–1204 编号无重叠。按 RPM 目标架构解包，档案 SHA 变化时刷新，CMake 前核对输入 SHA 及 ELF class、编码、类型、machine，Ninja 后新增显式模型 smoke。只改了 `packaging/`，没有修改 LLVM/Clang 的 C++ 文件、CMake 文件、LLVM 版本或原有 compiler flags。

spec 仍将 `TENSORFLOW_AOT_PATH` 指到打包 sysroot，`LLVM_INLINER_MODEL_PATH` 和 `LLVM_RAEVICT_MODEL_PATH` 保持 `none`，分别由 `LLVM_OVERRIDE_MODEL_HEADER_*`、`LLVM_OVERRIDE_MODEL_OBJECT_*` 指定预编译输入。原源码 `llvm/cmake/modules/TensorFlowCompile.cmake:73–89,114–143` 用 `configure_file(... COPYONLY)` 复制模型产物，`llvm/lib/Analysis/CMakeLists.txt:163` 加入 `LLVMAnalysis`，`llvm/lib/CodeGen/CMakeLists.txt:260` 加入 `LLVMCodeGen`。五个 XLA 对象通过 `LLVM_MLGO_EMBED_TF_XLA_RUNTIME_OBJECTS` 随 inliner 嵌入一次，`LLVM_MLGO_EXPORT_TF_XLA_RUNTIME=OFF`。独立 runtime 目标依赖预编译 archive，x86_64 上仍由未变的 CMake 生成一个 `tf_xla_runtime_dummy.c` 锚点，再用预编译 archive 覆写；它不新增 clang 的模型 TU。新增 `smoke.c` 也不链接到 clang。

`llvm/lib/Passes/PassBuilderPipelines.cpp:159` 的 `enable-ml-inliner` 初始化为 `InliningAdvisorMode::Default`，`llvm/lib/CodeGen/RegAllocEvictionAdvisor.cpp:31–32` 和 `RegAllocPriorityAdvisor.cpp:24–25` 的两个 advisor 也默认为 `Default`。普通 `-O2` 不因嵌入模型而选用 release advisor。PS3 的 smoke 专门以 `-Oz` 加 `-mllvm -enable-ml-inliner=release`、`-mllvm -ml-inliner-model-selector=official|custom` 和 `-mllvm -regalloc-enable-advisor=release` 运行，还要求缺 selector 时报告 `A model selector was not specified`。该约束会影响显式启用 release 模型的调用。 [PS3 spec](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363570/3/packaging/llvm.spec)

## PGO 计数与函数范围

直接包含两份变化的 AOT 头、由 clang 编译并进入产品的，是以下 **2 个 TU**。表中的函数数按 T profdata 的记录计，同一函数可能因 profile hash 或不同符号表示有多条记录。以源文件限定的局部名字、advisor 类名和具体模型模板名过滤，包含同一 TU 中可能不变的函数，以免只看模型入口漏掉初始化。无构建条件下，这个集合也无法包含所有可能被内联或经 ThinLTO 改写的机器函数，对**实际有变化的函数数**不作断言。 [67 条函数记录](#附录二--t-profdata-的函数计数)

| 归属 | 直接入口及主要函数 | T profdata 代理范围和计数 |
| --- | --- | --- |
| `LLVMAnalysis` · `llvm/lib/Analysis/MLInlineAdvisor.cpp:69` | `getReleaseModeAdvisor`、`MLInlineAdvisor::getAdviceFromModel`，以及 `ReleaseModeModelRunner<InlinerSizeModel>` 的构造、`evaluateUntyped`、`populateTensor`、析构等 | 模型包装 7 条，非零 0，计数 0。TU 31 条，非零 1，计数 299，来自 `_GLOBAL__sub_I_MLInlineAdvisor.cpp`。 |
| `LLVMCodeGen` · `llvm/lib/CodeGen/MLRegAllocEvictAdvisor.cpp:53` | `createReleaseModeAdvisorProvider`、`createReleaseModeAdvisorAnalysisLegacy`、`MLEvictAdvisor::tryFindEvictionCandidatePosition`，以及 `ReleaseModeModelRunner<RegAllocEvictModel>` 对应入口 | 模型包装 7 条，非零 0，计数 0。TU 22 条，非零 6，计数 8,699，其中 8,561 来自 `RegAllocScoring::runOnMachineFunction`。 |

对 SHA256 为 `39171c4a5fcb6166ac86d6d47ad16c7890527a73e66c26f035fb910288f496aa`、52,530,416 B 的保留 T profdata，用与同一 LLVM RPM 产物配套的 22.1.8 `llvm-profdata show --all-functions --counts` 直接读取。它是 IR PGO，`entry_first=0`。逐条累加全部 `Block counts`，结果与工具总计一致。分母是 176,654 条函数记录和 121,828,403,143 个计数；两组共 67 条（约 0.038%），非零 7 条，计数合计 8,998（约 **0.00000739%**）。预编译模型及 XLA 原生对象本身不经本轮 IR 插桩；模型入口未查到对应 IR profile 条目。这个比例不是匹配率或时间占比。两份头及其传递依赖可改变局部 CFG/hash；现有证据表明这些路径对普通训练的覆盖极小，不能据此声称全量 PGO 匹配已实测。 [T G3 文件回执](132_pgo_pair_generation.md) · [PGO 匹配方法与 UNKNOWN 的口径](131_pgo_match_method.md)

## BOLT 二进制影响与产品校验

对 x86_64 的两份模型和五个嵌入 runtime 对象执行 `readelf -SW/-sW`。直接替换的七个对象定义函数符号条目从 **162** 变为 **167**（旧版本有 155 个唯一符号名，含别名/COMDAT 影响）；可执行节合计 **203,384 → 156,421 B**，约为历史 G7 原 `.text` 80,773,998 B 的 **0.252% / 0.194%**；`.rodata*`、`.data*`、`.bss*` 合计 **420,574 → 614,040 B**，净增 193,466 B，约为历史 pre-BOLT ELF 212,234,128 B 的 **0.091%**。这些是对象节的量级，合并、垃圾回收、对齐及 ThinLTO 会改变最终 ELF。仅按名字对现有 T fdata 的 **859,669** 个记录的两端做匹配（去掉 BOLT 实例及编译器局部后缀），155 个旧 AOT/XLA 名字中仅撞到一个可共享的 `std::vector<long>::~vector()`。67 个 advisor 范围中的 7 个名字命中，均为初始化/评分，包括两个全局初始化器。组合模型推理入口没有命中。该检查提供低风险量级，地址、内联、全局布局变化和 stale 结果仍须在实际 PS3 ELF 上核对。 [G7 ELF/BOLT 基线与计数](166_g_chain.md) · [QB 1244197 门禁](177_qb_toolchain.md)

历史 T 有两个直接参照。旧 G7 `N/M/S/U/Q = 19654/164403/0/1/600`，`R=0.005088%`、`S/N=0%`。基于 PS7 的 1244197 复用同一 profile，`N/M/S/U/Q = 19654/164403/1/1/600`，`R=0.010176%`、`S/N=0.005088%`。相对于两项各 5% 的门禁，结合默认策略和上述命中范围，预计 PS3 仍有足够余量。这条预期不替代门禁。 [G7 证据](166_g_chain.md) · [QB 证据](177_qb_toolchain.md)

对 `f048dbf8` 的 `packaging/clang-bolt-helper.py` 和 `llvm-profiles.manifest` 的核对如下。

| 层级 | 记录或严格校验的内容 |
| --- | --- |
| 训练/重链身份 | `provenance.bolt_input` 记录 pre-BOLT ELF 的 `bytes` 和 `sha256`（`ebf8581b041d992d285c246cb0ba188baf0f3b6e42a32ff9a0be6c67bd31257d`）。`provenance.source_identity`、`ir_source_identity` 分别记录 PGO/BOLT 正式构建与 IR 训练的提交、tree、快照、recipe/config。另有 `tools.instrumented_clang.sha256`。此候选的 `provenance` 没有用于校验现有 clang 的 build-id。 |
| 打包输入 | helper L113–175 选择 `(project,pgo,bolt)` 唯一行，核对 manifest 状态、格式、LLVM 版本，并严格核对压缩和解压文件的名称、大小、SHA256。当前 QB 测试提交允许 `UNQUALIFIED`。没有读取 `provenance` 来比较待构建 clang 的 SHA、build-id 或源码 tree。现有清单只含 T 行，D 仍需自己的合格映射。 |
| BOLT 运行和打包 | helper L98–103、L369–380 检查 `.fdata`，L1712–1716 检查工具版本，L1740–1755 在待处理 ELF 上执行 BOLT 并记录当次 `input_sha256`。这个 hash 不同本身不会拒收。L895–909 要求 `(S+U)/(N+U)` 和 `S/N` 均 ≤5%，禁止 `infer-stale`，缺失/重复/错误的必要计数会失败。当次构建中的 strip、debuglink、安装产物身份检查另行生效。 |

## 19 个提交的本地重放

普通 `git rebase --onto 6ab323adf088581eec9e557a69078475ce327f49 de305f2c4de2721c7aeb5a677cd0ee32c3be505c` 出现两次内容冲突，均是 **`packaging/llvm.spec` 的 Source 声明**。在独立稀疏工作树仅为完成验证做了机械合并。

| 停点 | 原冲突及合并方法 |
| --- | --- |
| 2/19，`229298e2d939`（*stage paired PGO assets and verification gates*） | PS3 在 Source1005 后插入新的 MLGO 来源，批次 2 在同位置插入 PGO 来源。保留所有 MLGO 行，并保留 PGO 条件块。 |
| 9/19，`84e89e572c8d`（*keep disabled PGO source expansion stable*） | 批次 2 将同一 PGO 块移动到 `%{?llvm_pgo_sources}` 的展开。保留 PS3 的 Source1006–1011、1029、1030，并让 PGO 块由原有移动后的宏展开。 |

19/19 完成，无其他冲突。临时 HEAD `04d92759e5a3bb445178bf259b86bcb6c2709c4a`，tree `2818f3b6c26aa754918a47d48fa2716968281a35`。静态核对 Source ID 唯一，MLGO smoke 与 PGO prepare 均保留，helper、manifest、两份 T profile 与原候选逐字节一致，`git diff --check` 通过。候选重放未推送，无构建结果。

## D 的时机与必要时的重采集耗时

建议当前 **在 363570 合入前继续 D 的普通参数采集**。保留现有收据，合入后用同一组训练参数和新基线验收 D/T 行。在最终 BOLT 门禁超过 5% 时只重训对应项目的 BOLT，已有新基线 pre-BOLT ELF 可直接从 G6 开始。若将 release MLGO 作为正式训练参数，等模型和选择器定稿后再从 G1 开始采集对应项目的整对 profile。D 的实际计数仍以其生成结果为准，本次没有读取 182 的产物。

| 重采集场景 | 用历史 T 实测作量级估算 |
| --- | --- |
| 已有新基线 pre-BOLT ELF，从 G6 开始 | G6 370.086 s、G7 155.387 s、G8 50.021 s，合计约 **9 分 35 秒**，另计准入等待。 |
| 复用 PGO，从 G4 开始 | 160 的 G4 约 **2 小时 13 分**，构建产物已出，后续交接失败计入这段时间。G5 实际工具构建和重链曾在约 **20 分钟** 的两次尝试间隔内完成，恢复复用仅 32.873 s。从 G4 到 G8 约 **2 小时 23 分至 2 小时 43 分**。 |
| G1–G8 整对重采集 | 再加 G1 插桩 clang 约 61 分 47 秒（产物已出，后续归档步骤有准备故障）、G2 239.723 s、G3 13.129 s，估计 **约 3 小时 30 分至 3 小时 50 分**，不含准入和重试。 |

[历史 G1–G3](132_pgo_pair_generation.md) · [G4 时间和交接原文](160_g_chain.md) · [G5–G8 时间和收据](166_g_chain.md)

## 附录一 · PS3 的完整 spec diff

<details>
<summary>展开 git diff --full-index PS7 PS3 -- packaging/llvm.spec</summary>

```diff
diff --git a/packaging/llvm.spec b/packaging/llvm.spec
index c46b127744158a867c64dc03bb4962ef2f874278..4f0ffedeafbe3f8e2697bb385a55da947e67afcb 100644
--- a/packaging/llvm.spec
+++ b/packaging/llvm.spec
@@ -64,13 +64,26 @@ License:   NCSA
 Source0:   %{name}-%{version}.tar.gz
 Source1001: llvm.manifest
 
-# Bundled MLGO AOT assets for the inliner and regalloc models.
+# Bundled MLGO AOT assets, split by component and target architecture.
 # These override build-time AOT compilation, avoiding the need for TensorFlow
 # Python in GBS.
-Source1002: mlgo_arm_model.tar.gz
-Source1003: mlgo_aarch_model.tar.gz
-Source1004: mlgo_x86_model.tar.gz
+# The combined inliner requires -ml-inliner-model-selector whenever
+# -enable-ml-inliner=release is used; without it, compilation fails with
+# "A model selector was not specified". The "official" selector uses the
+# MLGO-provided model, and "custom" uses the model trained in-house on
+# linux-rpi data.
+Source1002: mlgo_inliner_armv7l.tar.gz
+Source1003: mlgo_inliner_aarch64.tar.gz
+Source1004: mlgo_inliner_x86_64.tar.gz
 Source1005: llvm-static-archives-native.py
+Source1006: mlgo_regalloc_armv7l.tar.gz
+Source1007: mlgo_regalloc_aarch64.tar.gz
+Source1008: mlgo_regalloc_x86_64.tar.gz
+Source1009: mlgo_runtime_armv7l.tar.gz
+Source1010: mlgo_runtime_aarch64.tar.gz
+Source1011: mlgo_runtime_x86_64.tar.gz
+Source1029: verify-mlgo-inputs.py
+Source1030: mlgo-input-checksums.json
 Source1200: clang-bolt-v2.fdata.xz
 Source1201: clang-bolt-helper.py
 
@@ -78,10 +91,34 @@ Source1201: clang-bolt-helper.py
 BuildRequires: util-linux
 %endif
 
+# Select by RPM target because %%{_arch} can be arm on armv7l builds.
+%ifarch armv7l
+%define mlgo_asset_arch armv7l
+%define mlgo_sources "%{SOURCE1002}" "%{SOURCE1006}" "%{SOURCE1009}"
+%endif
+%ifarch aarch64
+%define mlgo_asset_arch aarch64
+%define mlgo_sources "%{SOURCE1003}" "%{SOURCE1007}" "%{SOURCE1010}"
+%endif
+%ifarch x86_64
+%define mlgo_asset_arch x86_64
+%define mlgo_sources "%{SOURCE1004}" "%{SOURCE1008}" "%{SOURCE1011}"
+%endif
+%define mlgo_unpack_assets() \
+mlgo_source_checksums=$(sha256sum %{mlgo_sources}) || exit 1 \
+if [ "$mlgo_source_checksums" != "$(cat mlgo_verify_assets/.archive-sha256 2>/dev/null)" ]; then \
+    rm -rf mlgo_verify_assets || exit 1 \
+    mkdir -p mlgo_verify_assets || exit 1 \
+    for mlgo_source in %{mlgo_sources}; do \
+        tar -C mlgo_verify_assets -xzf "$mlgo_source" || exit 1 \
+    done \
+    printf '%%s' "$mlgo_source_checksums" > mlgo_verify_assets/.archive-sha256 || exit 1 \
+fi
+
 
 %{!?mlgo_build_jobs: %define mlgo_build_jobs 6}
 %{!?mlgo_verify_configure_only: %define mlgo_verify_configure_only 0}
-# binutils-devel below also supplies readelf for the hybrid linkage assertion.
+# binutils-devel below also supplies readelf for the MLGO and hybrid linkage checks.
 BuildRequires: cmake
 BuildRequires: python3
 BuildRequires: python3-devel
@@ -210,16 +247,7 @@ Python bindings to parts of the Clang library
 %prep
 %setup -q
 %if %{with mlgo}
-mkdir -p mlgo_verify_assets
-%ifarch armv7l
-tar -C mlgo_verify_assets -xzf %{SOURCE1002}
-%endif
-%ifarch aarch64
-tar -C mlgo_verify_assets -xzf %{SOURCE1003}
-%endif
-%ifarch x86_64
-tar -C mlgo_verify_assets -xzf %{SOURCE1004}
-%endif
+%mlgo_unpack_assets
 %endif
 
 %build
@@ -374,20 +402,10 @@ export CFLAGS CXXFLAGS LDFLAGS
 
 # Set up MLGO AOT model paths from bundled verify assets
 %if %{with mlgo}
-# Ensure verify assets exist even when %%prep is skipped (incremental builds)
-if [ ! -d mlgo_verify_assets ]; then
-    mkdir -p mlgo_verify_assets
-%ifarch armv7l
-    tar -C mlgo_verify_assets -xzf %{SOURCE1002}
-%endif
-%ifarch aarch64
-    tar -C mlgo_verify_assets -xzf %{SOURCE1003}
-%endif
-%ifarch x86_64
-    tar -C mlgo_verify_assets -xzf %{SOURCE1004}
-%endif
-fi
+# Refresh when %%prep was skipped and the source archives changed.
+%mlgo_unpack_assets
 MLGO_AOT_DIR="$PWD/mlgo_verify_assets"
+python3 -B "%{SOURCE1029}" --arch %{mlgo_asset_arch} --checksums "%{SOURCE1030}" "${MLGO_AOT_DIR}" || exit 1
 MLGO_BUILD_DIR="$PWD/build"
 MLGO_RUNTIME_OBJECTS="${MLGO_AOT_DIR}/xla_runtime_objects/xla_compiled_cpu_function.cc.o;${MLGO_AOT_DIR}/xla_runtime_objects/cpu_function_runtime.cc.o;${MLGO_AOT_DIR}/xla_runtime_objects/custom_call_status.cc.o;${MLGO_AOT_DIR}/xla_runtime_objects/executable_run_options.cc.o;${MLGO_AOT_DIR}/xla_runtime_objects/runtime_single_threaded_matmul_f32.cc.o"
 MLGO_REQUIRED_RUNTIME_OBJECTS="xla_compiled_cpu_function.cc.o cpu_function_runtime.cc.o custom_call_status.cc.o executable_run_options.cc.o runtime_single_threaded_matmul_f32.cc.o"
@@ -577,6 +595,35 @@ ninja -j %{mlgo_build_jobs}
 %else
 ninja -j %{mlgo_build_jobs}
 %endif
+%if %{with mlgo}
+# Run the embedded models through the new clang: each inliner selector with the
+# release regalloc advisor, then require that a missing selector is rejected
+# rather than silently ignored.
+mlgo_smoke_dir="${MLGO_BUILD_DIR}/../mlgo_smoke"
+rm -rf "${mlgo_smoke_dir}" || exit 1
+mkdir -p "${mlgo_smoke_dir}" || exit 1
+cat > "${mlgo_smoke_dir}/smoke.c" <<'EOF_MLGO_SMOKE'
+static int mlgo_add(int a, int b) { return a + b; }
+int mlgo_smoke(int x) { return mlgo_add(x, 1) * mlgo_add(x, 2); }
+EOF_MLGO_SMOKE
+for mlgo_selector in official custom; do
+    bin/clang -Oz -c "${mlgo_smoke_dir}/smoke.c" -o /dev/null \
+        -mllvm -enable-ml-inliner=release \
+        -mllvm -ml-inliner-model-selector="${mlgo_selector}" \
+        -mllvm -regalloc-enable-advisor=release || {
+        echo "MLGO_SMOKE_FAILED selector=${mlgo_selector}" >&2; exit 1;
+    }
+done
+if bin/clang -Oz -c "${mlgo_smoke_dir}/smoke.c" -o /dev/null \
+    -mllvm -enable-ml-inliner=release 2> "${mlgo_smoke_dir}/no-selector.err"; then
+    echo "MLGO_SMOKE_FAILED missing selector was accepted" >&2; exit 1
+fi
+grep -q 'A model selector was not specified' "${mlgo_smoke_dir}/no-selector.err" || {
+    cat "${mlgo_smoke_dir}/no-selector.err" >&2
+    echo "MLGO_SMOKE_FAILED unexpected error without selector" >&2; exit 1;
+}
+echo MLGO_SMOKE_PASS
+%endif
 %ifarch x86_64
 %if %{llvm_hybrid_enabled}
 # These drivers must retain component linkage even when BOLT is disabled.
```

</details>

## 附录二 · T profdata 的函数计数

<details>
<summary>展开 67 条记录（组、计数器数、计数和、反修饰函数名）</summary>

```text
group	counters	sum	function
inliner:header	15	0	llvm::ReleaseModeModelRunner<llvm::InlinerSizeModel>::ReleaseModeModelRunner<std::vector<llvm::TensorSpec, std::allocator<llvm::TensorSpec> > >(llvm::LLVMContext&, std::vector<llvm::TensorSpec, std::allocator<llvm::TensorSpec> > const&, llvm::StringRef, llvm::EmbeddedModelRunnerOptions const&)
inliner:header	1	0	llvm::ReleaseModeModelRunner<llvm::InlinerSizeModel>::~ReleaseModeModelRunner()
inliner:header	3	0	llvm::InlinerSizeModel::StaticData()
inliner:header	1	0	llvm::ReleaseModeModelRunner<llvm::InlinerSizeModel>::evaluateUntyped()
inliner:header	14	0	llvm::ReleaseModeModelRunner<llvm::InlinerSizeModel>::populateTensor(unsigned long, llvm::TensorSpec const&, llvm::StringRef, bool&)
inliner:header	1	0	llvm::InlinerSizeModel::~InlinerSizeModel()
inliner:header	3	0	llvm::ReleaseModeModelRunner<llvm::InlinerSizeModel>::~ReleaseModeModelRunner()
inliner:TU	4	0	llvm::MLInlineAdvisor::~MLInlineAdvisor()
inliner:TU	1	0	llvm::MLInlineAdvice::updateCachedCallerFPI(llvm::AnalysisManager<llvm::Function>&) const
inliner:TU	82	0	llvm::MLInlineAdvisor::getInitialFeatureMap()
inliner:TU	1	0	llvm::MLInlineAdvisor::getAdviceFromModel(llvm::CallBase&, llvm::OptimizationRemarkEmitter&)
inliner:TU	1	0	MLInlineAdvisor.cpp;llvm::AssumptionCache& llvm::function_ref<llvm::AssumptionCache& (llvm::Function&)>::callback_fn<llvm::MLInlineAdvisor::getAdviceImpl(llvm::CallBase&)::$_0>(long, llvm::Function&)
inliner:TU	10	0	MLInlineAdvisor.cpp;std::_Function_handler<std::unique_ptr<llvm::MLModelRunner, std::default_delete<llvm::MLModelRunner> > (std::vector<llvm::TensorSpec, std::allocator<llvm::TensorSpec> > const&), llvm::getReleaseModeAdvisor(llvm::Module&, llvm::AnalysisManager<llvm::Module>&, std::function<bool (llvm::CallBase&)>)::$_0>::_M_invoke(std::_Any_data const&, std::vector<llvm::TensorSpec, std::allocator<llvm::TensorSpec> > const&)
inliner:TU	22	299	MLInlineAdvisor.cpp;_GLOBAL__sub_I_MLInlineAdvisor.cpp
inliner:TU	47	0	llvm::MLInlineAdvisor::MLInlineAdvisor(llvm::Module&, llvm::AnalysisManager<llvm::Module>&, std::function<std::unique_ptr<llvm::MLModelRunner, std::default_delete<llvm::MLModelRunner> > (std::vector<llvm::TensorSpec, std::allocator<llvm::TensorSpec> > const&)>, std::function<bool (llvm::CallBase&)>)
inliner:TU	32	0	llvm::MLInlineAdvisor::getAdviceImpl(llvm::CallBase&)
inliner:TU	3	0	llvm::MLInlineAdvice::recordInliningWithCalleeDeletedImpl()
inliner:TU	4	0	llvm::MLInlineAdvisor::getSkipAdviceIfUnreachableCallsite(llvm::CallBase&)
inliner:TU	2	0	llvm::MLInlineAdvisor::getCachedFPI(llvm::Function&) const
inliner:TU	4	0	llvm::MLInlineAdvice::~MLInlineAdvice()
inliner:TU	4	0	MLInlineAdvisor.cpp;std::_Function_handler<std::unique_ptr<llvm::MLModelRunner, std::default_delete<llvm::MLModelRunner> > (std::vector<llvm::TensorSpec, std::allocator<llvm::TensorSpec> > const&), llvm::getReleaseModeAdvisor(llvm::Module&, llvm::AnalysisManager<llvm::Module>&, std::function<bool (llvm::CallBase&)>)::$_0>::_M_manager(std::_Any_data&, std::_Any_data const&, std::_Manager_operation)
inliner:TU	4	0	llvm::getReleaseModeAdvisor(llvm::Module&, llvm::AnalysisManager<llvm::Module>&, std::function<bool (llvm::CallBase&)>)
inliner:TU	12	0	llvm::MLInlineAdvisor::onSuccessfulInlining(llvm::MLInlineAdvice const&, bool)
inliner:TU	8	0	llvm::MLInlineAdvice::reportContextForRemark(llvm::DiagnosticInfoOptimizationBase&)
inliner:TU	6	0	llvm::MLInlineAdvice::MLInlineAdvice(llvm::MLInlineAdvisor*, llvm::CallBase&, llvm::OptimizationRemarkEmitter&, bool)
inliner:TU	3	0	llvm::MLInlineAdvice::recordUnsuccessfulInliningImpl(llvm::InlineResult const&)
inliner:TU	3	0	llvm::MLInlineAdvice::recordUnattemptedInliningImpl()
inliner:TU	30	0	llvm::MLInlineAdvisor::onPassEntry(llvm::LazyCallGraph::SCC*)
inliner:TU	1	0	llvm::MLInlineAdvisor::getLocalCalls(llvm::Function&)
inliner:TU	9	0	llvm::MLInlineAdvisor::print(llvm::raw_ostream&) const
inliner:TU	1	0	llvm::MLInlineAdvisor::~MLInlineAdvisor()
inliner:TU	3	0	llvm::MLInlineAdvice::recordInliningImpl()
inliner:TU	17	0	llvm::MLInlineAdvisor::getInitialFunctionLevel(llvm::Function const&) const
inliner:TU	3	0	llvm::MLInlineAdvisor::getModuleIRSize() const
inliner:TU	1	0	llvm::MLInlineAdvisor::getMandatoryAdviceImpl(llvm::CallBase&)
inliner:TU	6	0	llvm::MLInlineAdvisor::getMandatoryAdvice(llvm::CallBase&, bool)
inliner:TU	18	0	llvm::MLInlineAdvisor::onPassExit(llvm::LazyCallGraph::SCC*)
inliner:TU	1	0	llvm::MLInlineAdvice::~MLInlineAdvice()
eviction:header	15	0	llvm::ReleaseModeModelRunner<llvm::RegAllocEvictModel>::ReleaseModeModelRunner<std::vector<llvm::TensorSpec, std::allocator<llvm::TensorSpec> > >(llvm::LLVMContext&, std::vector<llvm::TensorSpec, std::allocator<llvm::TensorSpec> > const&, llvm::StringRef, llvm::EmbeddedModelRunnerOptions const&)
eviction:header	14	0	llvm::ReleaseModeModelRunner<llvm::RegAllocEvictModel>::populateTensor(unsigned long, llvm::TensorSpec const&, llvm::StringRef, bool&)
eviction:header	1	0	llvm::ReleaseModeModelRunner<llvm::RegAllocEvictModel>::~ReleaseModeModelRunner()
eviction:header	3	0	llvm::ReleaseModeModelRunner<llvm::RegAllocEvictModel>::~ReleaseModeModelRunner()
eviction:header	1	0	llvm::ReleaseModeModelRunner<llvm::RegAllocEvictModel>::evaluateUntyped()
eviction:header	3	0	llvm::RegAllocEvictModel::StaticData()
eviction:header	1	0	llvm::RegAllocEvictModel::~RegAllocEvictModel()
eviction:TU	1	23	MLRegAllocEvictAdvisor.cpp;initializeRegAllocScoringPassOnce(llvm::PassRegistry&)
eviction:TU	1	23	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::RegAllocScoring::getAnalysisUsage(llvm::AnalysisUsage&) const
eviction:TU	3	46	MLRegAllocEvictAdvisor.cpp;_GLOBAL__sub_I_MLRegAllocEvictAdvisor.cpp
eviction:TU	26	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::ReleaseModeEvictionAdvisorProvider::ReleaseModeEvictionAdvisorProvider(llvm::LLVMContext&)
eviction:TU	1	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::MLEvictAdvisor::canEvictHintInterference(llvm::LiveInterval const&, llvm::MCRegister, llvm::SmallSet<llvm::Register, 16u, std::less<llvm::Register> > const&) const
eviction:TU	1	23	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::RegAllocScoring::~RegAllocScoring()
eviction:TU	1	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::ReleaseModeEvictionAdvisorAnalysisLegacy::logRewardIfNeeded(llvm::MachineFunction const&, llvm::function_ref<float ()>)
eviction:TU	1	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::MLEvictAdvisor::tryFindEvictionCandidatePosition(llvm::LiveInterval const&, llvm::AllocationOrder const&, unsigned int, unsigned char, llvm::SmallSet<llvm::Register, 16u, std::less<llvm::Register> > const&) const
eviction:TU	10	0	MLRegAllocEvictAdvisor.cpp;llvm::DenseMapBase<llvm::DenseMap<unsigned int, (anonymous namespace)::LIFeatureComponents, llvm::DenseMapInfo<unsigned int, void>, llvm::detail::DenseMapPair<unsigned int, (anonymous namespace)::LIFeatureComponents> >, unsigned int, (anonymous namespace)::LIFeatureComponents, llvm::DenseMapInfo<unsigned int, void>, llvm::detail::DenseMapPair<unsigned int, (anonymous namespace)::LIFeatureComponents> >::grow(unsigned int)
eviction:TU	1	8561	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::RegAllocScoring::runOnMachineFunction(llvm::MachineFunction&)
eviction:TU	111	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::MLEvictAdvisor::extractFeatures(llvm::SmallVectorImpl<llvm::LiveInterval const*> const&, llvm::SmallVectorImpl<float>&, unsigned long, long, long, float, llvm::SmallVectorImpl<llvm::LRStartEndInfo>&) const
eviction:TU	1	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::ReleaseModeEvictionAdvisorAnalysisLegacy::getAnalysisUsage(llvm::AnalysisUsage&) const
eviction:TU	1	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::MLEvictAdvisor::~MLEvictAdvisor()
eviction:TU	1	23	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::RegAllocScoring::getPassName() const
eviction:TU	2	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::ReleaseModeEvictionAdvisorAnalysisLegacy::doInitialization(llvm::Module&)
eviction:TU	16	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::ReleaseModeEvictionAdvisorProvider::getAdvisor(llvm::MachineFunction const&, llvm::RAGreedy const&, llvm::MachineBlockFrequencyInfo*, llvm::MachineLoopInfo*)
eviction:TU	1	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::MLEvictAdvisor::~MLEvictAdvisor()
eviction:TU	1	0	MLRegAllocEvictAdvisor.cpp;llvm::Pass* llvm::callDefaultCtor<(anonymous namespace)::RegAllocScoring>()
eviction:TU	74	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::MLEvictAdvisor::tryFindEvictionCandidate(llvm::LiveInterval const&, llvm::AllocationOrder const&, unsigned char, llvm::SmallSet<llvm::Register, 16u, std::less<llvm::Register> > const&) const
eviction:TU	2	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::ReleaseModeEvictionAdvisorAnalysisLegacy::~ReleaseModeEvictionAdvisorAnalysisLegacy()
eviction:TU	2	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::ReleaseModeEvictionAdvisorProvider::~ReleaseModeEvictionAdvisorProvider()
eviction:TU	2	0	MLRegAllocEvictAdvisor.cpp;(anonymous namespace)::ReleaseModeEvictionAdvisorProvider::~ReleaseModeEvictionAdvisorProvider()
```

</details>
