# 224 · 365211 对外承诺与月底交付计划

**365211 已于 2026-12-10 23:30:55 PST 合入 tizen_base（`67192b4ef0f409fe1853cb4f503f40ac4acebda0`），承诺 C1–C6 转为维护承诺。** [合入收尾与里程碑一](225_milestone1.md)

**目标是 2026-12-31 完成 PGO/BOLT 生成技能和维护流程。** 12 月 18 日补齐 G2 警告处理、资格包导出及流程差距，12 月 24 日完成 Native Server 的 T/D 实跑和 Base-Dev 基准，12 月 31 日完成 LLVM 全量 PGO 匹配度测量、嵌套子图设计和交付报告。当前最明确的缺口是 G2 发现静态计数器耗尽仍会继续，以及缺少面向 HQ 的资格包导出。文档已经将基准列为资格步骤，驱动也已把构建配置和训练文件摘要列为刷新触发条件。 [差距清单](../../tools/bolt/results/task224/gaps.json) · [当前资格包样本](../../tools/bolt/results/task224/qualification-sample.md)

## 回复存档

**四点回复已发布。** 首次只读查询时未见回复。报告提交前复核发现，2026-12-10 22:14:40 PST，用户在 PS2 的 `packaging/llvm-profiles.manifest` 文件级评论中发布了完整四点正文。Gerrit 同时生成一条顶层事件，显示 `Code-Review+1 Verified+1` 和一条评论。本次查询中，回复正文只出现在这一条文件级评论。以 Gerrit SSH 查询和 NoteDb 逐字核对，发布所在 NoteDb 提交为 `02d5606a91fb513181b626631b0f06665ec99205`，PS2 仍为 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`（NEW）。下表来源引用已发布正文的编号，日期和具体交付按本次任务要求。 [365211 PS2](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2) · [回复原文与时间](../../tools/bolt/results/task224/gerrit-reply.json) · [PS1 评审](216_gerrit_review.md) · [PS2 评审](223_hq_review2.md)

## 承诺清单

| 编号 | 来源 | 承诺与触发条件 | 负责交付物 | 当前状态与证据 |
| --- | --- | --- | --- | --- |
| C1 | 第 1 点，READY / pgo_match | 12-31 前完成阶段 2 的完整 LLVM 测量。方法可靠后作为单独变更提交。共享 PC 磁盘不足时转 Native Server。 | 维护者交付完整分子/分母、覆盖说明、热点 TU 负例、耗时和阈值建议。方法经验证后由审阅人走独立变更。 | 小程序 7/7 已通过。完整测量曾因磁盘不足跳过，尚无 LLVM 全量值。 [阶段 1 和磁盘记录](222_night.md) |
| C2 | 第 4 点，嵌套 libc++ 子构建 | 12-31 前定稿设计。未来几个月启用 libc++ / libc++abi 模块时，同一个启用变更必须覆盖各子图。 | 设计由 LLVM 构建维护者评审。启用变更同时交付子图门禁、负例、实际生成子图的构建证据和 libFuzzer 产物核对。 | 两组 PS2 QB 未启用所问的子构建。当前 PS2 只审计主图。 [源码与两份日志](223_hq_review2.md) |
| C3 | 第 3 点，826 条警告 | 12-18 前补齐 G2 门禁。G2 命中警告时停止并提示提高 `-vp-counters-per-site` 后重训。G1 的同一警告只记录。 | 技能维护者更新训练驱动、失败收据、门禁文档和夹具。 | 已证实既有 826 条在 G1，G2 为 0。现行驱动只有后置统计。 [警告与合并收据](../../tools/bolt/results/task217/t-training-receipts.json) |
| C4 | 第 2 点，资格记录按需提供 | 12-18 前完成英文导出命令，生成并核对当前 T/D 样本。此后按需提供。 | 技能维护者交付只读导出命令、字段和脱敏测试，以及可独立阅读的英文资格包。 | 当前样本已按现有证据汇编。自动导出待做。 [英文样本](../../tools/bolt/results/task224/qualification-sample.md) · [PS2 QB 记录](222_night.md) |
| C5 | 第 1 点，Base-Dev 基准待补 | 12-24 前在安静的主机窗口完成 Base-Dev 受控基准。调节器须实测为 `performance`。 | 基准执行者交付编译器和语料身份、配对 CPU 时间和区间、对象一致性及逐 TU 数据。 | Base-Dev 已通过 PS2 QB，尚无受控编译时间。Toolchain 已有受控方法和数据。 [基准规程和对照结果](168_benchmark_controlled.md) |
| C6 | 第 2 点，生成与维护流程 | 12-18 补齐文档和驱动，12-24 完成 T/D 实跑，12-31 冻结。每次输入变化按触发规则刷新并重新资格认证。 | 技能维护者发布一致的技能、参考、驱动和使用指南。执行者返回两个项目的端到端收据，发布维护者保存两组 QB 和基准记录。 | 程序支持分项目 G1–G8、摘要恢复和版本绑定，已做本机真实 preflight 与 dry-run。Native Server 的 PS2 实跑待验证。 [主机验证现状](215_host_verify.md) · [维护工作流](../workflow/llvm-pgo-bolt-refresh.md) |
| C7 | G1/G4 参数一致性 | 每次刷新都对齐同一项目的 RPM 优化参数，G2 前核对影响 CFG 的编译选项。 | 维护技能交付 G4 预览图、逐编译目标的差异和 G1 门禁收据。 | 流程已修复，下次刷新生效。 [参数归因与验证](229_weekend.md) |
| C8 | Unified ARM 加速包事故 | 下次 LLVM 发布前申明依赖修复，并核对两个 Base 和 Unified 消费快照。发布后核对两个 ARM 加速 ELF 的 PHDR 映射，在对应构建根试跑 Clang。 | 发布维护者交付快照、打包工具版本、RPM 摘要、PHDR 核对以及版本与最小 C 编译结果。 | 旧 patchelf 在改写新 clang 解释器时把 PHDR 地址错移 2 MiB。发布文档和维护工具已补上检查。 [事故证据](231_unified_triage.md) · [流程与验证](232_night.md) |

### C2 · 嵌套子图设计

- 在 `compiler-rt/cmake/Modules/AddCompilerRT.cmake` 的 `add_custom_libcxx` 中，用 ExternalProject 步骤依赖把检查插在子项目 **configure 完成之后、build 开始之前**。按实际启用的 target/arch 记录预期子图，包含 `libcxx_tsan_*`、`libcxx_msan_*`、`libcxx_fuzzer_*`。以生成根内解析后的子目录为准。配置成功后缺失预期的 `build.ninja`、图越出生成根、命令无法解析或审计超时，均报错。未启用的子项目在配置记录中有明确状态。 [现有子项目配置，第 703–738 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/cmake/Modules/AddCompilerRT.cmake#703)
- 在子目录中复用现有 Ninja 命令查询和同一 Clang 驱动的 `-###` 探针，按 runtime-only 判定编译和链接边的有效参数。任何 profile-use 都报错。记录子图路径、检查数量、Ninja 调用次数与耗时。子图使用有上限的时限，缺失、注入和超时均须可定位。启用变更同时保留主图门禁与最终包运行时审计。 [PS2 主图查询与扫描](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/packaging/clang-bolt-helper.py#845)
- 验收必须包含真正生成这些子图的 Linux 配置。提供 libc++ 和 libc++abi 源路径，对 MSan 打开相应测试配置，实际记录三个目标族及其架构子图。干净图应通过。在每类图至少注入编译或链接方向的有效 profile-use，覆盖编译、链接、预期图缺失和超时。Fuzzer 的安装步骤必须依赖检查。其 `libc++.a` 经 `-r` 部分链接进入发布的 `fuzzer`、`fuzzer_no_main` 和 `fuzzer_interceptors` 归档，应核对实际链接输入，并复查最终归档成员。启用变更还应复跑 T/D 的打包对照。 [libFuzzer 部分链接与发布目标，第 138–177 行](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/fuzzer/CMakeLists.txt#138)

### C3 · 静态计数器门禁

`refresh.py` 在 G2 检查 sysroot 并单独编译一个冒烟输入，之后调用 `pgo_pair.py` 的训练流程。训练过程检查每次调用是否成功并生成一个非空 profile。含 `LLVM Profile Warning` 的行只在 G8 收集，既晚于 G3 合并，也没有以静态计数器耗尽为失败条件。`gates.md` 目前也只要求分阶段记录。这是待实现的门禁。 [G2 入口](../../tools/skills/tizen-llvm-offline-profile/scripts/refresh.py#L182) · [逐输入训练](../../tools/skills/tizen-llvm-offline-profile/scripts/pgo_pair.py#L543) · [G8 警告统计](../../tools/skills/tizen-llvm-offline-profile/scripts/pgo_pair.py#L655) · [门禁说明](../../tools/skills/tizen-llvm-offline-profile/references/gates.md#L16)

G1 在本阶段收据中登记警告数量及原文，允许继续。G2 对冒烟和每次训练的实际进程日志检查 `Running out of static counters`，首次命中便保留输入编号、原文和产物摘要，输出英文恢复说明，退出且不签发成功收据，从而阻止 G3。该选项控制插桩时分配的计数器。恢复时应在私有构建中用较高 `-vp-counters-per-site` 准备插桩编译器，再用干净输出重新训练，并记录新编译器的摘要。验收夹具覆盖仅 G1 有警告、G2 冒烟命中、正常 G2 输入命中、T/D 无警告通过。 [诊断和计数器实现](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/profile/InstrProfilingValue.c#123)

拟用的英文恢复提示：

> Training ran out of static value-profile counters. Increase `-vp-counters-per-site` for the instrumentation build, then repeat training with a fresh output directory.

### C4 · 资格包导出

现有样本覆盖 23 个输入的顺序、架构、字节数和 SHA256，四个发布资产压缩前后的身份、T/D 各八阶段的摘要和原收据哈希、两次 G7 与两次 QB 的 BOLT 数据、两组实际 PS2 QB 和已有 Toolchain 基准。样本将历史 Toolchain 基准、已通过的 PS2 打包验证与尚待补齐的 Base-Dev 基准分开呈现。原收据的定位留在本报告和证据仓库，面向 HQ 的摘录可以独立交付。 [英文样本](../../tools/bolt/results/task224/qualification-sample.md) · [T 生成记录](166_g_chain.md) · [D 生成记录](195_weekend.md) · [两组 QB](222_night.md)

建议 12-18 交付 `refresh.py export`，一次读入 T/D 两边的阶段收据、发布 manifest、QB 审计和基准结果，以稳定字段和公开编号渲染英文 Markdown。现有 `report` 只返回一个项目的状态历史，`host_verify.py` 的输出也含本地路径，须做单独导出。拟议接口尚未实现：

```sh
python3 -B "$SKILL/scripts/refresh.py" --config "$REFRESH_CONFIG" export \
  --evidence "$QUALIFICATION_INPUTS" --output "$QUALIFICATION_REPORT"
```

导出验证项目、LLVM 版本、阶段产物链、manifest 分项和实际 QB 选择摘要。对缺项明确标成待验证，身份冲突则退出。公开模板只取白名单字段，使用稳定的收据名称和 SHA256，外部链接限可公开审核的 QB 证据。导出后对 Markdown 及链接检查 GitHub 链接、仓库名、内部路径、任务编号、sandbox 名及 AI 字样，检查通过再写可交付文件。验收用相同输入导出同一份内容，并验证恶意或误录字段、身份不符和历史缺项的行为。 [现有 CLI](../../tools/skills/tizen-llvm-offline-profile/scripts/refresh.py#L613) · [本地主机报告](../../tools/skills/tizen-llvm-offline-profile/scripts/host_verify.py#L639)

### C5 · Base-Dev 基准排期

计划在 **12-22 至 12-24 PST** 使用 **Native Server 的专用安静窗口**，与两对 profile 的实跑顺序安排，基准期间该主机无其他构建或测量。先以 Base-Dev PS2 QB 1255391 的成品编译器为 PGO+BOLT，核对 SHA256、运行时加载环境和测试语料。对照优先选同一源码、相同 Base-Dev 快照和参数下关闭 PGO 的兼容成品（保留仅 BOLT 对照，有同基线无优化版则一并登记）。若只有不同源码或快照的对照，登记差异，等待同源对照才给出 PGO 收益结论。

验收时记录固定性能核与 `performance` governor 的读数，确认无并行构建、内存充足且没有换页或热降频影响。主测沿用固定启动路径、预热、逐轮轮换和 177 个留出 TU，复测用固定单核和 30 个最长 TU。保存实际频率与温度、CPU 时间、配对置信区间和每个对象的逐字节比较。Native Server 无法取得调节器或安静窗口时，改用维护者确认的专用主机窗口。共享 PC 只有在其他任务自然结束且 owner 已设置 governor 后才作为备选，不调整或中断其他任务。 [受控基准方法](168_benchmark_controlled.md) · [资格步骤](../../tools/skills/tizen-llvm-offline-profile/references/qualification.md#L8)

### C6 · 实现和文档逐条核对

| 承诺 | 已对齐 | 差距和补齐项 |
| --- | --- | --- |
| 两对独立生成，每阶段写带哈希的收据 | `SKILL.md`、`per-project.md` 指定独立的快照、配置、插桩和 PGO 编译器。驱动按项目读取独立配置，使用阶段检查点核对输出 SHA256 和字节数。 | 约定各阶段必出的产物与日志摘要。实际 `refresh.py` 的 G4 返回产品门禁 JSON，检查点未列出 G4 编译器身份。保留 G4→G5 交接的编译器及日志摘要，使回报能从收据复核产物。将 `per-project.md` 的 G5/G7 记录明确放到外置 provenance，由 manifest 摘要关联。 [项目约束](../../tools/skills/tizen-llvm-offline-profile/references/per-project.md#L8) · [G4 收据](../../tools/skills/tizen-llvm-offline-profile/scripts/refresh.py#L197) · [检查点](../../tools/skills/tizen-llvm-offline-profile/scripts/pgo_pair.py#L768) |
| G1 插桩 → G2 23 次训练 → G3 合并 → G4 PGO → G5 重链 → G6 BOLT 插桩和训练 → G7 匹配 → G8 压缩和 manifest | 工作流已有八阶段表，`training-set.md` 与两种训练调用共用的清单覆盖 10 个预处理源 × 两目标，加 3 个合成源。G3 限 23 个文件。G8 含版本、文件和摘要并分开写 provenance。 | 在 workflow 的 G2/G6 行写出 20+3 的构成，明确 G2 冒烟编译单独执行，其产物不进入 23 项训练或 G3。把 C3 恢复写入 `gates.md`、`common-failures.md` 和回报模板，避免只在 G8 看到警告。 [阶段表](../workflow/llvm-pgo-bolt-refresh.md#run-or-resume-generation) · [训练清单](../../tools/skills/tizen-llvm-offline-profile/references/training-set.md) · [双模式调用与 G3](../../tools/skills/tizen-llvm-offline-profile/scripts/pgo_pair.py#L583) · [manifest 规范](../../tools/skills/tizen-llvm-offline-profile/references/manifest-schema.md) |
| LLVM 版本变化会在 CMake 前拒绝旧 profile，两对重生成或关闭 PGO。配置与训练变化也须刷新 | PS2 以 `%{version}` 做非空字符串精确比较。workflow 明列构建配置、训练身份和有序 flags，`refresh.py check` 的比较字段已含 `build_conf_sha256`、`training_sha256`、快照和 `compiler_flags`。 | Quick path 的 `training_sha256` 只取 `SHA256SUMS`，仅变更训练目标、行内参数时可漏报。把顺序、目标、有序 argv 和输入摘要统一进训练身份，补仅改单项的回归。workflow 还列工具链变化，比较字段未单列该身份。固定有效的工具链身份，或明确由哪个快照/输入锁检测。把相同触发列表写进 `SKILL.md`。 [版本规则](../../tools/skills/tizen-llvm-offline-profile/SKILL.md#L31) · [刷新触发](../workflow/llvm-pgo-bolt-refresh.md#refresh-llvm-pgo-and-bolt-profiles) · [比较字段](../../tools/skills/tizen-llvm-offline-profile/scripts/refresh.py#L33) · [Quick path 输入提取](../../tools/skills/tizen-llvm-offline-profile/scripts/host_verify.py#L424) · [PS2 版本检查](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/packaging/clang-bolt-helper.py#135) |
| 每次资格认证有 BOLT 门禁、T/D 各一次 QB 和编译时间基准 | **`qualification.md` 已把 benchmark 列为必需步骤**，要求实际集成提交、两组 QB、留出 TU、同核和逐字节比对。`gates.md` 已给出两项均 ≤5%。两份 PS2 QB 都有打包时复查证据。 | 在工作流直接列出 G7 通过后、每次使用 profile 打包均复查的门限与两次 QB、编译时间对照，补基准入口与持久证据格式。`host_verify run` 的 PASS 只表示生成成功，应在交接中区分生成和资格状态。修正报告对缺失 Ninja 预算的 120 s 旧默认，缺值明示或按实际 300 s 字段回报。 `common-failures.md` 的 G5 ELF 和 BOLT 工具摘要对照用外部阶段收据，发布 manifest 只携带 profile 资产身份。 [资格步骤](../../tools/skills/tizen-llvm-offline-profile/references/qualification.md#L3) · [门禁表](../../tools/skills/tizen-llvm-offline-profile/references/gates.md) · [故障说明](../../tools/skills/tizen-llvm-offline-profile/references/common-failures.md#L10) · [主机报告字段](../../tools/skills/tizen-llvm-offline-profile/scripts/host_verify.py#L626) · [QB 实测](222_night.md) |

## 交付里程碑

日期均为 PST，截止当日结束。以下是计划窗口和准入条件。

| 截止 | 交付物和验收 | 所需资源 | 风险和替代安排 |
| --- | --- | --- | --- |
| **2026-12-18** | C3 的 G1/G2 警告策略、失败收据和夹具。C6 四项差距在 skill、references、workflow 与脚本中对齐。C4 只读导出命令与 T/D 样本。两种项目夹具的 CLI、字段、脱敏、检查点、仅改 build.conf 或训练 argv 的触发测试及全部技能测试通过。 | 共享 PC 可做源码、文档和夹具检查。后续测试放用户服务内，轻量编译上限 8 GiB、CPUQuota 400%，遵守 swap 关闭、低优先级和 idle I/O。不占用完整构建窗口。 | 历史收据会缺字段或分散在多次接续中。以现有逐阶段样本为固定夹具，缺项显示待验证，禁止合成成功值。 |
| **2026-12-24** | ClineSR 在 Native Server 以 PS2 运行 `host_verify.py` 的 setup、dryrun 和 T/D 两次真实 run，顺序执行。以真实 `RUN PASS`、两个配对 manifest、16 份阶段收据及门禁日志验收。使用相应的生成快照，T `tizen-base-toolchain_20261127.122133`，D `tizen-base-dev_20261127.025007`。C5 Base-Dev 基准完成并进资格包。 | 预留 12-19 至 12-22 的 Native Server 生成窗口，其后留出专用基准窗口。下载权限、GBS 构建权限、用户 systemd、两个快照/sysroot 及 PS2 对象在开跑前核对。每个项目包含 G1、G4 两次完整构建。 | Native Server 的可用性、静默窗口和完整构建准入目前尚无实测确认。12-19 前确认访问和容量。若 12-22 仍无完整构建准入或同源基准对照，保留已完成项目，受影响的实跑或基准改排 **2027-01-05**，月底报告标为待验证。 |
| **2026-12-31** | C1 阶段 2 完成，用 PS2 与现有 T profdata 取得完整 LLVM 的分子、分母、去重、诊断覆盖率和耗时，验证改动热点 TU 能触发预期增量，并给出阈值建议。C2 设计定稿。冻结 skill 与 workflow，交付报告列清实跑、QB、基准、对外资格包与未完成项。 | 计划 12-25 至 12-29 安排一段独占的完整构建窗口和轻量 TU 复编。先核对共享 PC 准入。磁盘不足即转 Native Server，并与 C5/G1–G8 的专用窗口串行。 | 若 12-29 仍无任一主机准入，C1 全量测量改排 **2027-01-08**，12-31 保留已验收的技能和流程版本及明确的挂起项，验收后补齐最终冻结记录。pgo_match 的单独变更待方法实证和另行授权。 |

共享 PC 和 Native Server 的执行计划沿用现行驱动准入。G1/G4 工作区可用至少 **336,578,967,135 B**，`MemoryMax = min(MemAvailable − 8 GiB, 20 GiB)`，按页取整，14 GiB 起用 4/4/1，10 GiB 起用 2/2/1。G2/G3 预留 4 GiB、上限 6 GiB、串行。G5/G7/G8 预留 4 GiB、最低 8 GiB。G6 预留 2 GiB、最低 16 GiB，单线程。后续构建置于 systemd 用户服务，swap 关闭，CPUQuota 800%、Nice 10、CPUWeight 50、idle I/O。资源不足每 10 分钟复测。低于 **42,949,672,960 B** 时，看门狗只停本次 worker，按已配置的私有构建根清理。共享 PC 上 AutoFDO 等任务独立运行。Native Server 的 ClineSR 回传文件和报告，由维护者保存。 [资源规则](../../tools/skills/tizen-llvm-offline-profile/references/resource-budget.md)

本次交付为只读调查、计划、差距清单和英文样本。验收发生在上述后续窗口。
