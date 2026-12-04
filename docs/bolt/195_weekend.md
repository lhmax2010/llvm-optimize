# 195 · Base-Dev profile 与批次 2 周末计划

<!-- summary -->
最终基线候选已推送，head `6b06e0a95b49faecbe305481784e7f077a0e116b`。 周一用户需要在 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` 上按此 head 核对构建。Toolchain 快照 `tizen-base-toolchain_20261127.122133`，加入 Gerrit 361324。Base-Dev 快照 `tizen-base-dev_20261127.025007`。
<!-- /summary -->

195 接管 194 的等待时，194 的 G5-D 已通过，G6-D 尚未开始。195 重用原合并 profdata `0c44aff4a54b07716e1946da621c8ccb635b28f4c21cc4e88c86648bbe5fe32b`、重链 clang 和同构建根的私有运行库。两个接续服务没有重叠运行。 [194 的 G5 和准入记录](194_g5d_fix.md)

只读查询确认 364463 PS3 `d8c2616de0e78918ea0c8540f26262b1b430f1fc` 与 363570 PS4 `d690b3a182db27ea100b574c5b31c352ffc90aef` 都已合入。初查 `tizen_base` 指向 363570 PS4。与旧候选基线相比，只有 BOLT helper 的 364463 风格差异，没有 Clang 源码、编译参数、MLGO 模型或 spec 差异。B 启动时重新查询。 [初查完整 diff](../../tools/bolt/results/task195/initial-baseline.diff)

G6-D 保留 2 GiB、需要至少 16 GiB MemoryMax、BOLT 单线程。G7 和 G8 保留 4 GiB、至少 8 GiB。B 在 A 已推送时开始。若 A 至 2026-12-06 20:00 PST 尚未推送，B 以届时候选开始，并保留原 head。只做静态检查，不启动 V-T。C 只准备本地发布系列。


G6-D 的实测 cgroup 峰值约 15.9 GiB，23 项训练均得到样本。G8 添加了 D 的两种 PGO 开关映射，保持 `UNQUALIFIED`。T 行不变，删除 D 行的临时夹具仍按批次 1，错误资产仍被拒绝。D 的原始 profdata 为 52,530,384 B，fdata 为 190,871,634 B。 [八组合与回退证据](../../tools/bolt/results/task194/integration-1/D-integration-static.json) · [A 收据](../../tools/bolt/results/task194/D-push.json)

记录控制进程曾因 `bolt-v4` 并发写入和低内存配额退出。已加入远端 ref 冲突重试，并接管原 B 子单元继续收集证据。C 首轮前置核对漏计了 QB 测试提交对 helper 状态策略的改动。重放回退提交时恢复 READY 检查，保留缺项目行回退，再以两种 manifest 状态和完整静态套件验证。 [C 首轮原文](../../tools/bolt/results/task195/C-first-attempt.log)

刷新工作流通过 82 项单测。T/D 各完成八阶段 dry-run，含 G1/G4 原生导出及预检计划，没有启动 GBS。新刷新驱动的实际完整构建未在本任务执行。 [dry-run 汇总](../../tools/bolt/results/task195/workflow-dry-run.json) · [工作流提交与测试收据](../../tools/bolt/results/task195/workflow-verification.json)

本周末没有访问 QB。周一待 QB 和基准测试通过后，才使用本地独立 READY 提交。按本次基线 diff 判断，无需因这几处 helper 风格变动单独做 V-T。

<!-- dynamic -->
## A：D 生成

| 阶段 | 结论 | 时间（PST） | MemoryMax（B） | 秒数 |
|---|---|---|---:|---:|
| G5-D | PASS | 2026-12-03T20:03:10-08:00 | 12181344256 | 3.766 |
| G6-D | PASS | 2026-12-04T07:34:31-08:00 | 21474836480 | 360.471 |
| G7-D | PASS | 2026-12-04T07:35:24-08:00 | 21258203136 | 41.903 |
| G8-D | PASS | 2026-12-04T07:37:20-08:00 | 21474836480 | 106.159 |

G7-D `-stale-threshold=5`，R=0.005088%，S/N=0.000000%。

新增 D 行时的快进 head `2cc2f3c439f087f54492d2aa6802d7d68a53149a`。
[D 的 profile 和推送收据](../../tools/bolt/results/task194/D-push.json)

## B：最终基线

状态 **PASS**。

基线 `d690b3a182db27ea100b574c5b31c352ffc90aef`，对照旧基线 `c30757b915c42602195df330a15fd8d1aad9142f`。

- Gerrit 364463 PS3 `d8c2616de0e78918ea0c8540f26262b1b430f1fc`，MERGED。
- Gerrit 363570 PS4 `d690b3a182db27ea100b574c5b31c352ffc90aef`，MERGED。

No Clang build-input changes; no new V-T build needed on the baseline delta alone.
[完整基线差异](../../tools/bolt/results/task195/baseline.diff)

旧 head `2cc2f3c439f087f54492d2aa6802d7d68a53149a` 保存在 `refs/retained/llvm-pgo-bolt-2cc2f3c4`。
[B 静态检查](../../tools/bolt/results/task195/candidate-static-checks.json) · [带 lease 的推送结果](../../tools/bolt/results/task195/B-published.json)

## C：评审材料

状态 **PASS**。

本地 `final-prep` 为 `57e376feb51430564c7ecc57dfdcb14428dcaba5`。READY 提交为 `3cf736384fb9b0fe8c63103f7ddf9500f674ccd8`。
[评审材料](195_review_packet.md)

## D：LLVM 更新工作流

刷新工具、英文维护手册和离线夹具已交付。
[工作流](../workflow/llvm-pgo-bolt-refresh.md) · [测试原文](../../tools/bolt/results/task195/workflow-tests.log)
