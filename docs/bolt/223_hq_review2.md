# 223 · 365211 PS2 的 HQ 评审

**两条 HQ 意见中，0 条需要修改代码。当前无需 PS3，也无需重跑 QB。** 第一条指出了主 Ninja 图的审计边界。两组 PS2 QB 的配置和源码条件均表明未启用所问的三个嵌套 libc++ 子构建，本报告补齐这项证据。第二条需要回复资格记录的位置和 826 条警告的归属。G3 合并清单与 G2 的 23 个训练产物逐项一致。PS2 没有新增评分，reviewbot 没有新增意见。

## Gerrit 原文与评分

Gerrit SSH 查询和 NoteDb 均指向 365211 PS2 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`，状态为 `NEW`。本次核对的 NoteDb 提交为 `8f3a9a4ababf077a0e9b3861ab7e61e457ac99bb`。时间均为 PST（UTC−08:00）。 [Gerrit PS2](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2) · [评论、评分和核对记录](../../tools/bolt/results/task223/hq-comments.json)

### 人工顶层 · Dongkyun Son · 2026-12-10 15:35:15 · PS2

```text
Patch Set 2:

(2 comments)

Questions for @lhmax2025 on PS2 (see inline comments).
```

### 人工行内 · Dongkyun Son · 2026-12-10 15:35:15 · PS2

`packaging/clang-bolt-helper.py` · 845

```text
verify_pgo_ninja only audits the main Ninja graph (ninja -t commands). ExternalProject libcxx sub-builds created by add_custom_libcxx (libcxx_tsan_*, libcxx_msan_*, libcxx_fuzzer_*) are not covered. Has anyone confirmed that -fprofile-instr-use is absent from those build directories? Could the audit be extended to nested builds?
```

### 人工行内 · Dongkyun Son · 2026-12-10 15:35:15 · PS2

`packaging/llvm-profiles.manifest` · 文件级，无具体行（Gerrit line 0）

```text
PS2 removes the status field and the provenance block (about 1470 lines), so pgo_match, bolt_match, the training recipes and the instrumentation warning summary are no longer in the repo. Where is this evidence kept now? With READY removed, I could not find a qualification record in the tree that justifies shipping these profiles. Could you point to it, or confirm it lives outside the tree?

Also, the instrumented build reported 826 'Running out of static counters' warnings in PS1. Has the impact on profile quality been assessed, and is a retrain with a higher -vp-counters-per-site planned?
```

### 系统上传与评分事件 · 显示为 Lin Hao · 2026-12-10 04:18:52 · PS2

```text
Uploaded patch set 2.

Outdated Votes:
* Code-Review+1 (copy condition: "changekind:NO_CHANGE OR is:MIN")
* Verified+1 (copy condition: "changekind:NO_CHANGE")
```

PS1 的 `Code-Review +1` 和 `Verified +1` 均由 Lin Hao 于 2026-12-09 20:12:02 给出，上传 PS2 时均未复制。PS2 的评分列表为空，HQ 的本次评审没有评分。与 222 E 的记录逐条比较，reviewbot 的 9 条顶层和 5 条行内记录均已收录。 [222 E 的原文](../../tools/bolt/results/task222/reviewbot/ps2-reviewbot.json)

## 意见 1 · 嵌套 libc++ 的 Ninja 图

**HQ 在问**，主图检查能否证明 `add_custom_libcxx` 创建的 TSan、MSan、Fuzzer 子构建没有使用 PGO，是否可以把审计扩展到这些子图。

**判断为需要补充证据。** PS2 只在传入的 build 目录查询 Ninja 图。初次 CMake 配置后和 BOLT 重新配置后各检查一次。`add_custom_libcxx` 通过 `ExternalProject_Add` 在 `${prefix}/build` 单独配置，传入子构建的 C/C++ flags。因此两次主图检查的记录都没有覆盖独立子图。打包后的运行时审计也没有检查子图的编译命令。 [主图查询，第 764–777 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/packaging/clang-bolt-helper.py#764) · [主图入口，第 845–861 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/packaging/clang-bolt-helper.py#845) · [初次门禁，第 579 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/packaging/llvm.spec#579) · [BOLT 重配与门禁，第 811–816 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/packaging/llvm.spec#811) · [子图配置，第 703–738 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/cmake/Modules/AddCompilerRT.cmake#703)

两份 x86_64 原始日志的 SHA256 均与 222 审计记录一致。CMake 初次配置的项目列表是 `clang;lldb;clang-tools-extra;lld;compiler-rt;openmp`，设置了 `LLVM_BUILD_TESTS=OFF` 和 `LLVM_INCLUDE_TESTS=OFF`。BOLT 重配只在项目列表加入 `bolt`。两个完整日志都没有出现 `libcxx_tsan_*`、`libcxx_msan_*` 或 `libcxx_fuzzer_*` 子构建，也没有显式传入 libc++ / libc++abi 路径或打开 `COMPILER_RT_INCLUDE_TESTS`。日志中的 `RTfuzzer_interceptors` 来自主图里的 compiler-rt，路径是 `projects/compiler-rt/lib/fuzzer/CMakeFiles/...`。 [CMake 命令和 Ninja 输出原文（含行号）](../../tools/bolt/results/task223/qb-nested-evidence.json)

| 项目 | 主要证据（x86_64 llvm 日志行） | 两次主图结果 |
| --- | --- | --- |
| Base-Dev，1255391 | CMake 743、17660。主图 Fuzzer 对象 10628。门禁 3315–3316、23505–23506。 | 两次均 0 违规、各查 874 条 runtime 编译边 |
| Toolchain，1255392 | CMake 790、17713。主图 Fuzzer 对象 9546。门禁 3362–3363、23558–23559。 | 两次均 0 违规、各查 874 条 runtime 编译边 |

源码给出了未生成这些子构建的条件。项目列表模式下，compiler-rt 只从 `LLVM_EXTERNAL_LIBCXX_SOURCE_DIR` 和 `LLVM_EXTERNAL_LIBCXXABI_SOURCE_DIR` 取得对应路径。TSan 和 Fuzzer 都要求这两个路径。MSan 的相应调用位于 tests 子目录，同样要求两个路径。当前 in-tree 的 `COMPILER_RT_INCLUDE_TESTS` 默认继承 `LLVM_INCLUDE_TESTS`，因此 MSan 的该测试子构建也不会启用。这些证据足以答复两组 QB 的范围。对启用了这些子构建的其他配置，现有两组日志无法确认子图里的 profile 参数。 [项目列表，第 256–275 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/llvm/CMakeLists.txt#256) · [libc++ 路径，第 802–808 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/CMakeLists.txt#802) · [TSan，第 21–34 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/tsan/CMakeLists.txt#21) · [Fuzzer，第 138–161 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/fuzzer/CMakeLists.txt#138) · [测试默认值，第 41–47 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/cmake/base-config-ix.cmake#41) · [MSan 测试入口，第 89–91 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/msan/CMakeLists.txt#89) · [MSan 子构建条件，第 132–143 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/msan/tests/CMakeLists.txt#132)

若后续明确要求覆盖这些子构建，可在 PGO 构建中，于 `AddCompilerRT.cmake` 第 703–738 行注册的子图配置完成后、开始编译前，对该子图调用现有 Clang 驱动探针，拒绝编译和链接的 profile-use。需要把缺失的预期子图报告为失败。这会扩大启用子构建时的门禁范围，profile 选择和默认配置保持原样。验证应包含一个确实启用了这些子构建的配置。若把这个改动纳入发布，再重跑 Toolchain 和 Base-Dev 确认现有配置。本轮只需补充上述证据。

**英文回复草稿**

> The two Ninja checks in PS2 audit the main graph. For the Toolchain and Base-Dev builds, the CMake project lists omit libc++ and libc++abi, neither build supplies those source paths, and tests are disabled. The logs show no TSan, MSan or Fuzzer libc++ sub-builds. Both main-graph checks passed with zero violations in each build. This confirms that the two tested configurations did not create the sub-builds in question. A configuration that enables them would need a separate check after each child graph is configured.
>
> https://quickbuild.tizen.org/build/1255392
> https://quickbuild.tizen.org/build/1255391

## 意见 2 · 资格记录与静态计数器警告

**HQ 在问**，manifest 去掉状态和 provenance 后，到哪里找这两对 profile 的发布依据。另问 826 条静态计数器警告是否影响 profile 质量，以及是否计划提高计数器数量重训。

**判断为不需要修改但需回复。** 资格证据保存在 LLVM 源码树外的维护报告和训练收据中。PS2 manifest 保留项目映射、LLVM 版本和资产身份。helper 在 CMake 之前校验版本、映射、文件名、大小和 SHA256。这些是打包校验。训练来源、匹配门禁的实测结果和编译速度分别由以下记录支持。 [manifest](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/packaging/llvm-profiles.manifest#1) · [helper 第 135–201 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/packaging/clang-bolt-helper.py#135) · [CMake 前的版本传参，第 463 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/packaging/llvm.spec#463)

| 证据 | 核对结果 |
| --- | --- |
| PS2 Base-Dev QB 1255391 | D 对，LLVM 22.1.8，资产摘要与清单一致。三架构通过，两次主图门禁 49.498 / 43.455 s。运行时审计、BOLT stale、strip 均通过，R = 0.005088%，S/N = 0.000000%。 [审计原文索引](../../tools/bolt/results/task222/qb/1255391/audit.json) |
| PS2 Toolchain QB 1255392 | T 对，LLVM 22.1.8，资产摘要与清单一致。三架构通过，两次主图门禁 52.406 / 74.661 s。运行时审计、BOLT stale、strip 均通过，R = 0.010176%，S/N = 0.005088%。 [审计原文索引](../../tools/bolt/results/task222/qb/1255392/audit.json) |
| 训练和成对来源 | T 的训练收据和 G3 合并命令见下文。D 的训练输入、合并结果和 BOLT 门禁有独立记录。 [训练集定义](../../tools/skills/tizen-llvm-offline-profile/references/training-set.md) · [D 训练记录](../../tools/bolt/results/task190/G2-D-inputs.json) · [D PGO 产物](../../tools/bolt/results/task190/G3-D-profdata.json) · [D BOLT 收据](../../tools/bolt/results/task194/G7-D-stale.json) |
| 既有 Toolchain 性能结果 | 受控测试中，PGO+BOLT 较未优化版降低约 17–20% CPU 时间，较仅 BOLT 降低约 4%，测试对象文件逐字节一致。这里引用的是既有基准记录。Base-Dev 的性能数据待补。 [受控基准](168_benchmark_controlled.md) |
| PGO 匹配率 | 单独研究的度量通过 7 个小程序用例，完整 LLVM 测量未运行。现有数值不足以给出发布 profile 的 PGO 匹配率。上表的 R 与 S/N 衡量的是 BOLT。 [度量与完整测量状态](222_night.md) |

收据把 826 条警告全部归于 **G1 插桩构建过程**。运行插桩编译器进行训练的 G2 为 **0 条**。G3 的输入参数逐项匹配 G2 的 23 个 `profraw` 路径，合并产物 SHA256 `39171c4a5fcb6166ac86d6d47ad16c7890527a73e66c26f035fb910288f496aa` 与 PS2 T 对的 manifest 和 QB 校验值一致。源码表明该警告对应静态节点池耗尽时无法记录新值，影响的是发出警告的进程。合并清单排除了这些编译器构建进程采集的数据。提高 `-vp-counters-per-site` 的效果尚未独立测量，当前证据没有显示需要因此重训。 [警告归属和 G3 完整参数](../../tools/bolt/results/task217/t-training-receipts.json) · [G2 收据](../../tools/bolt/results/task138-n-20261119/G2.json) · [G3 收据](../../tools/bolt/results/task138-n-20261119/G3.json) · [计数器实现，第 123–138 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/profile/InstrProfilingValue.c#123)

**英文回复草稿**

> The qualification record is maintained outside the LLVM source tree. It contains the training recipe, profile digests, and gate results. Both PS2 QBs passed on all three architectures. Toolchain used the T profile pair, with BOLT stale R of 0.010176% and S/N of 0.005088%. Base-Dev used the D pair, with R of 0.005088% and S/N of 0.000000%. Both builds passed the version and digest checks, both Ninja checks, the runtime audit, and the strip check. Earlier controlled Toolchain benchmarks showed about 17–20% lower compiler CPU time than the unoptimized build and about 4% lower CPU time than BOLT alone, with byte-identical object files. Base-Dev performance measurements and a full LLVM PGO match measurement are still pending.
>
> The 826 warnings were recorded while building the instrumented compiler. The training run recorded zero of these warnings. The merge receipt lists exactly the 23 raw profiles produced by that run and matches the shipped Toolchain profile digest. Samples from the instrumented build did not enter the release profile. We have not measured the effect of raising the counter limit, and the training evidence does not call for a retrain with a higher limit.
>
> https://quickbuild.tizen.org/build/1255392
> https://quickbuild.tizen.org/build/1255391

## 处理汇总

| 意见 | 处理 | 产品修改 | QB |
| --- | --- | --- | --- |
| 嵌套 libc++ 子图 | 补充两组配置、日志和源码条件，回复审计边界 | 无 | 无需重跑 |
| 资格记录与警告 | 指向源码树外的收据与 QB，说明 826/0/23 的来源及证据边界 | 无 | 无需重跑 |

合计 0 条需要修改，没有改动需要合并为 PS3。英文回复为草稿。
