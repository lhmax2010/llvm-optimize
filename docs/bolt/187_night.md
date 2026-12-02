# 187 · 批次 2 变基、D profile 和验证

<!-- task187-summary -->
**R 已通过并推送。** 当前候选为 `c2dadebafcfa02aef7f82635c889d77640580036`，仅包含 T 的两行 profile。 Q 等待 QB 终态。 C 等待 Q。 V 尚无实测。 [远端核对](../../tools/bolt/results/task187/r-remote.tsv)
<!-- /task187-summary -->

## 182 与 D 状态

用户在 187 补充中确认 182 未运行。开始时按任务名查询用户单元，未发现该任务的服务或计时器，`archive/task182` 不存在，已发布证据中也没有 182 报告或 D 的阶段收据。原远端候选 `f048dbf831b3ccb3b46ca3bd57c43d517aa7137b` 只有 T 的两行。D 尚无可复用的阶段产物。初始 /home 可用 227,138,351,104 B，MemAvailable 22,160,429,056 B，用户 manager 所列加载服务计数 53。 [T 清单校验](../../tools/bolt/results/task187/profile-receipts.json)

## R · 变基和远端核对

| 次序 | 证据 | 实际基线提交 |
|---|---|---|
| 1 · `tizen_base` | 361624 PS7 已合入 | `de305f2c4de2721c7aeb5a677cd0ee32c3be505c` |
| 2 · strip 门禁和英文诊断 | 364463 PS1，推送前仍为最新 PS | `041b63f149c0b38aee744d91a6a00adb3507b724` |
| 3 · MLGO | 363570 PS3，源提交 `6ab323adf088581eec9e557a69078475ce327f49` | `c30757b915c42602195df330a15fd8d1aad9142f` |

两项变更推送前在 Gerrit 均为 NEW。按用户指定顺序，先以 364463 PS1 为子提交，再重放 363570 PS3。基线之上共重放 19 个原提交。第一次 Source hunk 交叠时合并 MLGO Source1006–1011、1029、1030 和 PGO Source1202–1204。第二次 Source hunk 交叠时移除旧 PGO 内联声明，沿用批次 2 的宏展开，同时保留 MLGO 编号。176 的 strip 门禁提交保留于 19 项重放序列中，此处由 364463 提供等价的树变化。门禁三个函数与 364463 逐字节一致，英文诊断沿用 364463。 [364463](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/364463/1) · [363570 PS3](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363570/3) · [起点和 patch set](../../tools/bolt/results/task187/r-pre-push.tsv) · [重放历史](../../tools/bolt/results/task187/rebased-history.tsv) · [第一处冲突](../../tools/bolt/results/task187/conflict-sources.diff) · [第二处冲突](../../tools/bolt/results/task187/conflict-disabled-sources.diff)

- 远端唯一更新为 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`，lease 期望值 `f048dbf831b3ccb3b46ca3bd57c43d517aa7137b`。旧提交先保留为本任务 `llvm.git` 中的 `refs/retained/llvm-pgo-bolt-f048dbf8`。新 tree `e1dd40e28642e1bfbb8af42af6dff4160c3ea753`，`ls-remote` 一致。 [推送原文](../../tools/bolt/results/task187/r-push.log)
- Python 编译检查通过。ASCII 扫描 12 个文本文件零命中，另单列 12 个压缩输入。Tizen RPM 4.14.1 三架构展开通过，Source 编号均唯一。参数检查 T/D × PGO/BOLT 8/8。T 清单的两行共有 3 个资产引用，压缩前后大小和 SHA256 分别核对通过。Gerrit 推送提示部分沿用的提交说明超出建议列数。 [静态输出](../../tools/bolt/results/task187/static.log) · [ASCII 扫描](../../tools/bolt/results/task187/packaging-ascii.json) · [参数原文](../../tools/bolt/results/task187/argv.json)
- helper 393/393、strip 夹具 9/9。首次 helper 运行遗漏测试 harness 所需的相邻 spec 链接，另有一次 SIGHUP 夹具就绪超时。补上链接后完整重跑通过，测试和产品断言均原样。 [首次运行](../../tools/bolt/results/task187/helper-first-run.log) · [重跑](../../tools/bolt/results/task187/helper-tests.log) · [strip 夹具](../../tools/bolt/results/task187/layout-tests.log)

## F · 只有 T 清单行时的 Base-Dev 行为

**Base-Dev x86_64 会在 CMake 之前退出。** 候选默认开启 `clang_pgo`，spec 只限制到 x86_64，进入 `%build` 后依据 `llvm_release_build` 选中 D，并执行 `pgo-prepare … D … || exit 1`。helper 先查找项目、PGO、BOLT 的精确映射，缺行时返回 1。D 的两种 BOLT 组合实际执行参数验证得到以下原文。其余两架构的 D 展开没有 `pgo-prepare`。 [三架构展开和实际退出证据](../../tools/bolt/results/task187/D-fallback/result.json) · [八组合解析](../../tools/bolt/results/task187/argv.json)

```text
BOLT_GATE_FAILED: missing profile mapping: ('D', True, True)
BOLT_GATE_FAILED: missing profile mapping: ('D', True, False)
```

仅有 T 行的候选若需对 D 安全，最小方案是在 spec 识别原始构建项目之后，只在有资格的 T 上派生开启 `llvm_pgo_enabled`。D 继续执行 PGO 关闭分支，BOLT 自己的开关仍可开启并沿用 Source1200。显式以 `_without_clang_pgo 1` 展开 D x86_64 已验证该配方路径。D manifest 就绪后再启用 D 的 PGO 和成对 Source。该方案只记录于此。

<!-- task187-dynamic -->
## Q · QB 审计

登录后的首轮读取确认两个构建均为 Running，子任务分别是 1246204（89%）和 1246606（12%）。1246202 输入 LLVM `f048dbf8`、patchelf `3839c407`、keyutils `0a9e4351`。1246604 输入组合提交 `dd0acf2cf1573acc48693967892fa3e50004f580`，其父为 363570 PS3，叠加 364463 PS1 的 patch。每 30 分钟复核，最长等 8 小时。 [1246202](https://quickbuild.tizen.org/build/1246202/overview) · [1246604](https://quickbuild.tizen.org/build/1246604/overview)

## C · 工作区清理

清理须等 Q 到终态或到期，且计划已经推送。

完整构建磁盘线为 **336,578,967,135 B**，C 停止线为 **443,953,149,535 B**，看门狗为 **42,949,672,960 B**。构建 MemoryMax 按页取整，先扣除 8 GiB，再封顶 20 GiB。

## D 与 V · 阶段、门禁和准入

D 尚无配方交接、收据或成对文件。V-D 依赖该结果。
本次报告更新时间的 /home 可用空间为 217,527,758,848 B，MemAvailable 为 23,651,123,200 B。V-T 构建和相关门禁尚无实测结果。
<!-- /task187-dynamic -->

**明天的 QB。** Toolchain 使用 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` 的 `c2dadebafcfa02aef7f82635c889d77640580036`，快照固定为 `tizen-base-toolchain_20261127.122133`。Base-Dev 等包含实际 D 成对映射的同一分支新 head 和 D 配置确认后再触发。 [Toolchain 快照依据](184_llvm_base_check.md)
