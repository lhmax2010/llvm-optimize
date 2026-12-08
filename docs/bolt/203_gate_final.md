# 203 · Ninja PGO 驱动门禁确认修复

**Codex 的全部原始复现在 202 重现、在 203 按预期通过或拒绝。全量静态验证通过。测试分支更新 STOP。第一次带租约推送在本地 Git 打包阶段达到 180 秒超时。远端实测测试头 `be219ef577ad4e18e30c196de711c601846ec3dd`，发布头 `33cc2b12d08789448a1daba72164441654783fc9`。本轮 PGO+BOLT 测试组等待分支更新。** 发布提交 `33cc2b12d08789448a1daba72164441654783fc9`，本地 READY `222a4c9d63f6af4a77e908ffe8e68d133c6ed835`，QB 测试提交 `3b825516ec471840406114794170cd55886b5030`。四组 QB 无需设置项目 Macros。T 的启用与无宏对照均用 `tizen-base-toolchain_20261127.122133` 加 Gerrit 361324 PS6（沿用 201 的核对）。D 的两组均用 `tizen-base-dev_20261127.025007`。 [远端头](../../tools/bolt/results/task203/remote-after.tsv) · [提交收据](../../tools/bolt/results/task203/commits.json)

| QB 项目 | PGO+BOLT 测试分支 | 无宏对照分支 | 快照及附加变更 |
|---|---|---|---|
| Tizen-Base-Toolchain | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | `tizen-base-toolchain_20261127.122133` + 361324 PS6 |
| Tizen-Base-Dev | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | `tizen-base-dev_20261127.025007` |

## 评审文件

| 文件 | 字节 | SHA256 |
|---|---:|---|
| codex-review-202.md | 15156 | `d9787fe5fc17790eebddaf70bc9922891c5fd24756712dbf264e8d54a5d46ec4` |
| kimi-code-review-202.md | 8773 | `ffed726427d4d33398afebc5018eaa011b409aa9fc56bb6c5ee7a0f2c76b7388` |
| claude-code-review-202.md | 16596 | `b3493d87d1c459330d0e97488b252e7ebd1e7e7951c5511d8fab952a3b59d8ba` |

原先指定路径上的文件自述结论为 ready to upload。Kimi 参考哈希有 65 个十六进制字符，实际 SHA256 与其前 64 位相同，参考值末尾多一个 b。本机文件与归档副本逐字节一致。随后核对用户补交的 Codex 原文，15,156 B 和 SHA256 均匹配，评审者确认为 OpenAI Codex。Claude Code 正文为 ready to upload。三份原文均逐字节归档，原文件未删除。 [Codex](../../tools/bolt/results/task203/codex-review-202.md) · [Kimi](../../tools/bolt/results/task203/kimi-code-review-202.md) · [Claude Code](../../tools/bolt/results/task203/claude-code-review-202.md) · [身份 JSON](../../tools/bolt/results/task203/review-identities.json)

## 原始复现与修复前后

`C` 为保留的 Tizen clang 22.1.8，`P` 为原评审的 T profdata，`F=-fprofile-instr-use=$P`。计数元组顺序为主编译使用 PGO 数、运行时编译数、违规数。202 原始附录整段执行，203 夹具复用相同参数和输入。Claude 的有效链接也在 202 上复现了误拒。 [原命令](../../tools/bolt/results/task203/review-original.sh) · [202 原文](../../tools/bolt/results/task203/review-before.txt) · [203 原文](../../tools/bolt/results/task203/test_review_203.txt) · [Claude 链接反例](../../tools/bolt/results/task203/claude-sigchld-before.txt) · [逐条 JSON](../../tools/bolt/results/task203/review-after-cases.json)

| 项 | 附录原始命令或调用 | 202 实测 | 203 实测与处理 |
|---|---|---|---|
| 1 | 非默认无输入 Ninja 边 `$C $F -c a.cpp -o compiler-rt/bad.o`，配有 profiled `main.o` 和 unprofiled `compiler-rt/good.o` | 3 条编译，`(2,1,0)`，错误通过 | `(1,2,1)`，在原输出 `compiler-rt/bad.o` 拒绝。去掉 `$F` 的对照为 `(1,2,0)`。多输出边逐个保留目标和规则。 |
| 2a | `export CCC_OVERRIDE_OPTIONS=x$F && $C $F -c a.cpp -o main.o` | 实际驱动退出 0，唯一 cc1 没有 profile 路径。门禁 `(1,0,0)`，错误通过 | `(0,0,1)`，拒绝不受支持的 shell 前置命令。 |
| 2b | `cd compiler-rt && cd .. && $C -c a.cpp -o main.o` | `(0,1,0)`，被当作运行时编译而通过 | `(0,0,1)`，按最终目录和原输出归属主编译。加上 `$F` 的对照为 `(1,0,0)`。 |
| 3 | 在默认及忽略 SIGCHLD 的父进程运行 `$C -stdlib=invalid $F -c a.cpp -o main.o` | 驱动退出 1 仍打印 cc1。默认拒绝 `(0,0,1)`，忽略时错误通过 `(1,0,0)` | 两种父进程设置均拒绝 `(0,0,1)`。忽略 SIGCHLD 的有效链接 `$C a.o $F -o main` 通过，退出后恢复原设置。 |
| 4a | `clang_dry_run(driver, (), d, None, monotonic()+4)`，测试驱动创建 `started` 后休眠 .35 秒，夹具在观察到 marker 后调用 `record_cancel(SIGTERM, None)` | 取消已记录，探针仍返回 0 | 探针收到取消后结束进程组并传播 `CANCELLED`。 |
| 4b | `clang_dry_run(driver, (), d, None, monotonic()+.3)`，测试驱动 fork 后休眠 1.5 秒，后代计划在 .60 秒写 `finished-later` | 直接子进程超时，后代仍写出 marker | 直接子进程超时后已回收，后代已退出，未写出 marker。 |
| 5 | `$C -MD -MT $F $F -c a.cpp -o main.o` | 实际驱动退出 0，cc1 只有一个 profile 路径。门禁 `(0,0,1)`，误拒 | `(1,0,0)`。只保留 `-MT` 的操作数对照仍拒绝 `(0,0,1)`。 |

## 实现与补充验证

| 项 | 修复及对应测试 |
|---|---|
| 1 运行时归属 | 补充查询保留 Ninja 原目标和规则。运行时归属取明确的构建树路径、运行库命名以及驱动输出。只有收到驱动报告的缺失生成输入才临时替代，保留 `-o`。 |
| 2 shell | 逐字解析带引号的字面量、显式环境赋值、已知包装器和 `&&` 序列。按每次 `cd` 更新目录和环境。拒绝展开、重定向、子 shell、export 和其他未支持结构。历史图中的 CMake 链接占位与后置符号链接采用明确形式。OpenMP 的 `test-touch-rt/.success` 允许其固定的预备命令、已核对编译、固定测试程序和 stamp。 |
| 3/4 驱动进程 | 主线程在探针池期间恢复默认 SIGCHLD，探针独立成组。超时和取消先清理组再回收直接子进程。并行探针期间收到第二次信号也完成组清理。 |
| 5 cc1 操作数 | `-MD -MT` 保留的驱动级拼写是 cc1 的依赖目标操作数。依然核对真正的 cc1 profile 路径及驱动独立参数数目。 |
| 6 取消和日志 | 取消立即传播，双信号夹具没有 `PGO_NINJA_REPORT`。53 条真实违规的夹具在终端只打印前 50 条和总数，全部 53 条保留在 `violations.json`。 |
| 7 文案 | 资格拒绝使用 `profile manifest status`，区分 manifest 文档状态和行状态。三层状态验收通过。 |
| 8 耗时 | 门禁输出 `PGO_NINJA_TIMING`，含耗时、CPU affinity 数与 worker 数。保留共用的 120 秒预算和最多四个 worker。 |
| 9 对外文本 | 提交说明补齐段落和 Clang 驱动门禁说明。评论草稿包含启用方法、READY 前设置宏的失败、x86_64 的无效值遇到显式禁用仍失败，以及 ARM 不使用 PGO。 |

[修复 diff](../../tools/bolt/results/task203/driver-fix.diff) · [提交说明](../../tools/bolt/results/task203/commit-message.txt) · [评论草稿](../../tools/bolt/results/task203/gerrit-comment-draft.txt) · [READY diff](../../tools/bolt/results/task203/ready.diff) · [QB diff](../../tools/bolt/results/task203/qb.diff)

## 全量验证与发布

历史 G4 共 21,983 条记录，耗时 **38.531 秒**，使用 4 个 worker，6,448 个唯一驱动命令。5,357 条主编译和 873 条运行时编译通过，零违规。回放使用保留的 compilation database 和真实 Clang。已清理的输入路径在隔离目录重建，实际 QB 的图提取和两次门禁耗时仍待记录。 [完整回放](../../tools/bolt/results/task203/historical-g4.txt)

- 469 项测试通过，包含 393 项既有 helper、42 项 PGO、3 项项目策略、5 项归档重试、8 项 201 回归、8 项 202 驱动和 10 项本轮回归。 [验证状态](../../tools/bolt/results/task203/verification.txt) · [393 项原文](../../tools/bolt/results/task203/legacy-helper.txt)
- 发布和测试版本的 Tizen RPM 4.14.1 展开各 576/576，参数解析各 8/8。两套 ARM 回归通过。发布版本 144 个无宏组合与批次 1 一致，仅存在已知提示和空行差异。 [发布矩阵](../../tools/bolt/results/task203/rpm-release/matrix.json) · [测试矩阵](../../tools/bolt/results/task203/rpm-qb/matrix.json) · [发布 argv](../../tools/bolt/results/task203/rpm-release/argv.json) · [测试 argv](../../tools/bolt/results/task203/rpm-qb/argv.json)
- T/D 四组交叉资产均按预期拒绝。Python 编译通过，packaging 文本非 ASCII 零命中。 [交叉与状态原文](../../tools/bolt/results/task203/series.txt) · [ASCII 清单](../../tools/bolt/results/task203/packaging-ascii.json)

发布沿用 Change-Id `I9d7f501f2482c0fb0048a86abd9ce6206b95fd47`。READY 只改 manifest 状态，测试层沿用项目推断及 UNQUALIFIED 许可。旧头保存为 `refs/retained/llvm-pgo-bolt-be219ef5` 和 `refs/retained/llvm-pgo-bolt-release-ada4be69`。完整包构建和四组 QB 验证待执行。 [保留引用](../../tools/bolt/results/task203/retained.tsv) · [推送前](../../tools/bolt/results/task203/remote-before.tsv) · [发布推送](../../tools/bolt/results/task203/push-release.txt) · [首次会话原文](../../tools/bolt/results/task203/publish.txt) · [首次超时远端头](../../tools/bolt/results/task203/remote-after-qb-timeout.tsv) · [发布分支会话](../../tools/bolt/results/task203/publish-release-only.txt) · [推送后](../../tools/bolt/results/task203/remote-after.tsv)
