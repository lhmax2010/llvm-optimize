# 225 · 365211 合入收尾与里程碑一

## 零、合入收尾

**365211 已于 2026-12-10 23:30:55 PST 合入 `tizen_base`。** 合入的是 PS2，提交 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`。HQ（Dongkyun Son）最终评分为 **Code-Review +2**，时间为 23:26:50 PST。提交者另有 Code-Review +2 和 Verified +1。Gerrit SSH 查询、NoteDb 合入记录和远端 `tizen_base` 指向同一提交。按该提交读取的 `packaging/llvm.spec`、`packaging/clang-bolt-helper.py` 和 `packaging/llvm-profiles.manifest` 与 PS2 逐字节一致，无差异。224 计划顶部已登记合入及 C1–C6 转为维护承诺。 [365211](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2) · [评分、合入记录和文件摘要](../../tools/bolt/results/task225/merge.json) · [维护承诺](224_commitments_plan.md)

**已删除授权的 sandbox 分支。** 删除前 `git ls-remote` 确认 `refs/heads/sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` 的 head 为 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`。以该值为租约只删除这一个 ref。随后 `ls-remote` 返回空，未创建保留 ref。 [删除前 head](../../tools/bolt/results/task225/sandbox-before.tsv) · [远端删除回执](../../tools/bolt/results/task225/sandbox-delete.txt) · [删除后查询（空文件）](../../tools/bolt/results/task225/sandbox-after.tsv)

**首次合入后正式构建仍待构建。** 以 UTC 构建 ID 的启动时间比较合入时刻（2026-12-11 07:30:55 UTC）。在下列八个直接构建 LLVM 的工程中，可见的公开 RBS 和快照索引未列出合入后启动的正式任务。Toolchain 和 Base-Dev 已含合入哈希的 RBS manifest 分别是 `20261210.124421` 和 `20261210.124334`，与合入前的 QB 1255392、1255391 对应。它们的版本、两次 Ninja 时长、BOLT stale、运行时审计、strip 和三架构结果列入英文资格包的 **Qualification builds**，正式构建各项均待补。未观察到合入后正式构建失败日志。 [查询时间、索引和 manifest 证据](../../tools/bolt/results/task225/official-builds.json) · [Toolchain QB](https://quickbuild.tizen.org/build/1255392) · [Base-Dev QB](https://quickbuild.tizen.org/build/1255391)

| 工程 | 公开最新快照（查询时） | x86_64 预期 profile | 首次合入后正式构建 |
| --- | --- | --- | --- |
| Tizen-Base-Toolchain | 20261210.081010 | T | 待构建 |
| Tizen-Base-Dev | 20261210.081126 | D | 待构建 |
| Tizen-Base | 20261209.074413 | D | 待构建 |
| Tizen-Base-X | 20261210.021107 | D | 待构建 |
| Tizen-Base-SC | 20261007.051001 | D | 待构建 |
| Tizen-Base-ASAN | 20241028.001948 | D | 待构建 |
| Tizen-Base-X-ASAN | 20250924.111414 | D | 待构建 |
| Tizen-Base-Test | 20230914.120613 | D | 待构建 |

表中其他工程的 D 是按 x86_64 未定义初始 `_toolchain` 的选择规则推断。正式 worker 日志将用于确认实际选择、版本检查、两次 Ninja 门禁与各自用时、BOLT stale R 和 S/N、运行时审计、strip 及三架构状态。建议 **2026-12-14 PST** 复查公开索引，此后按首个正式构建发布时间补录。 [工程与宏证据](199_project_identity.md) · [项目选择规则](../../tools/skills/tizen-llvm-offline-profile/references/per-project.md)

## G01 · C3 静态计数器门禁

G1 从实际构建日志登记 `Running out of static counters` 的次数、行号和原文，保存在 `g1-static-counters.json` 并纳入阶段检查点。仅 G1 命中仍通过。G2 检查冒烟进程和随后 23 个训练进程的实际输出。任一个输入命中后，训练立即停在该输入，保留 `static-counter-failure.json`，记录输入编号（冒烟为 0）、训练输入名、日志首条原文以及现有输出的 SHA256 和字节数。失败非零退出，无 G2 PASS 检查点，因此 G3 不会开始。成功审计记录 24 个编译日志摘要，冒烟 profraw 保存在阶段子目录。 [门禁说明](../../tools/skills/tizen-llvm-offline-profile/references/gates.md) · [回归夹具和 G4 检查点](../../tools/skills/tizen-llvm-offline-profile/tests/test_refresh_receipts.py)

英文提示使用 224 中的版本。

> Training ran out of static value-profile counters. Increase `-vp-counters-per-site` for the instrumentation build, then repeat training with a fresh output directory.

## G02 · C4 资格包导出

实现 `refresh.py export --evidence … --output …`，支持用 `--config` 交叉核对 QB 快照。以登记的收据、发布 manifest、两组 QB 和基准记录为输入，输出英文 Markdown。选取固定字段，缺失证据显示 pending，阶段或摘要冲突失败，外发文本门禁在写文件前执行。样本包括现有 T/D 收据、资产哈希、两组 PS2 QB、G7 与打包的 stale 数值，以及独立的正式构建 pending 节。 [导出接口和输入格式](../../tools/skills/tizen-llvm-offline-profile/references/qualification.md#export-the-external-record) · [本次输入清单](../../tools/bolt/results/task225/qualification-inputs.json) · [英文资格包](../../tools/bolt/results/task225/qualification.md)

| 168 的受控口径 | PGO+BOLT / 未优化 [95% CI] | PGO+BOLT / 仅 BOLT [95% CI] |
| --- | --- | --- |
| 177 TU，多线程 | 0.8294 [0.8219, 0.8370] | 0.9637 [0.9611, 0.9663] |
| 30 TU，单线程 | 0.8037 [0.7922, 0.8165] | 0.9610 [0.9571, 0.9643] |

主结果用 TU 配对几何平均，分别对应降低 17.1% / 19.6% 和 3.6% / 3.9%，与已发布回复的口径一致。每轮总 CPU 中位数按整轮汇总，作为辅助数据保留。 [168 原表](168_benchmark_controlled.md) · [365211 回复存档](../../tools/bolt/results/task224/gerrit-reply.json)

## G03 · C6 维护流程

| 项目 | 结果 |
| --- | --- |
| 训练身份 | Quick path 直接调用 `refresh.py check --project`。检查对有序行、目标、完整训练参数（含分别用于 IR 和 BOLT 的附加参数）、输入字节数与 SHA256 计算统一摘要。单独改变目标、参数或顺序均触发刷新。 |
| 工具链身份 | 比较字段增加经快照 primary 校验的 x86_64 Clang、LLVM、GCC、GCC C++、binutils、lld RPM 版本。缺可用元数据时由快照 ID 和可用的 primary 锁追踪，并单独比较 build.conf SHA256。SKILL 与 workflow 的触发字段已同步。 [两组实际快照的版本核对](../../tools/bolt/results/task225/toolchain-identity.json) |
| 阶段说明 | G2/G6 明列同一组 23 次编译。G2 冒烟输出分开存放，排除在 G3 合并之外。 |
| 产物与收据 | G4 检查点登记编译器、产品日志及其 SHA256，G5 之前重新核对。G8 外置 provenance 保存 G5 ELF、G7 匹配计数和生成 manifest 中的资产条目。发布 manifest 的字段保持原样。 |
| 资格认证与报告 | 工作流列出每次使用 BOLT 打包时复查的 G7 门禁、T/D 两组 QB 和编译时间基准。host_verify 的 RUN PASS 表示生成通过。Ninja 预算按日志字段显示，旧记录缺值显示 missing。 |
| 旧检查点 | 缺少本次 G1/G2 审计或 G4 交接证据的旧检查点会明确报错。使用新工作目录重新生成即可避免用旧 G2 PASS 跳过新增检查。 |

[维护工作流](../workflow/llvm-pgo-bolt-refresh.md) · [主机报告脚本](../../tools/skills/tizen-llvm-offline-profile/scripts/host_verify.py) · [统一身份与检查点代码](../../tools/skills/tizen-llvm-offline-profile/scripts/refresh.py)

## G04–G07 · 后续交付

| 224 差距 | 状态与日期 |
| --- | --- |
| G04 · Base-Dev 受控基准 | 待专用安静窗口，按原计划 2026-12-24 PST。 |
| G05 · 完整 LLVM pgo_match | 待具备完整构建准入，按原计划 2026-12-31 PST。 |
| G06 · 嵌套 libc++ 门禁设计 | 224 已记录设计草案，计划 2026-12-31 PST 定稿。 |
| G07 · Native Server T/D 实跑 | 待按本次更新后的技能执行，按原计划 2026-12-24 PST。 |

## 测试与范围

全部技能测试 **136/136 通过，新增 16 项**。覆盖四种计数器场景、训练身份变化、工具链元数据、G4 产物替换、旧 G2 检查点、Ninja 预算缺失及导出身份冲突和脱敏。两次导出用同一组证据逐字节一致。

本次只运行轻量验证，无产品源码修改。使用共享主机的串行用户服务，MemoryMax 6 GiB，CPUQuota 400%，Nice 10，idle I/O，禁用 swap。Gerrit 只读，远端产品仓库写入只有经授权的 sandbox ref 删除。 [测试与两次导出校验](../../tools/bolt/results/task225/skill-tests.txt)
