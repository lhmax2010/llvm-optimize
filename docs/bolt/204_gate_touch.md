# 204 · OpenMP touch 双输出与 Ninja 查询去重

**两项门禁修复及全部静态验证通过。两个 QB 分支均已按指定租约更新，远端核对通过。** 发布提交暨发布分支头 `5ad2a9f7b61f5471d19090751fe764d7b1b513a9`，本地 READY `aa95eb412fb9040d1657b46a15eac1c3f0f1d8db`，QB 测试提交暨测试分支头 `ada9d62ef21896ec5cd5516a43ffb7a0912c0180`。四组 QB 均无需项目 Macros。T 的启用和无宏对照均用 `tizen-base-toolchain_20261127.122133` 加 361324 PS6（沿用 201 核对）。D 的两组均用 `tizen-base-dev_20261127.025007`。 [远端头](../../tools/bolt/results/task204/remote-after.tsv) · [提交收据](../../tools/bolt/results/task204/commits.json)

| 项目 | PGO+BOLT | 无宏对照 | 快照及附加变更 |
|---|---|---|---|
| Tizen-Base-Toolchain | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | `tizen-base-toolchain_20261127.122133` + 361324 PS6 |
| Tizen-Base-Dev | 同上 | 同上 | `tizen-base-dev_20261127.025007` |

## 修复与复现

| 项目 | 203 | 204 |
|---|---|---|
| OpenMP touch 的 `.success` 和 `test-touch` | 同一条真实规则的 stamp 通过，补查可执行输出时出现 1 条误拒 | 两个确切输出均通过，合计 0 条违规。保留原 cwd 和 shell 逐步检查 |
| 带 profile 的 OpenMP touch | 运行时 profile 选项应拒绝 | 两个输出均拒绝，共 2 条违规 |
| 额外 shell 命令及第三个输出名 | 超出原许可范围 | 追加 `export` 的两个输出均拒绝。其他输出名也拒绝 |
| 40 个零输入自定义目标 | 131 次 Ninja，24.843 秒 | 3 次 Ninja，0.284 秒，保留 44 个规范化后补查输出 |
| 40 个零输入目标加 10 个三输出自定义命令 | 241 次 Ninja，77.126 秒 | 55 次 Ninja，16.695 秒，保留 74 个规范化后补查输出 |
| 实际门禁计时行 | 无 Ninja 调用计数 | 双输出夹具的 `PGO_NINJA_TIMING` 报告 3 次 Ninja，与实际调用数一致 |

OpenMP 夹具直接提取归档 Tizen LLVM `build.ninja` 的第 60255–60256 行。保留两个相对输出、两个 CMake 绝对别名、执行顺序和 `KMP_VERSION=1`，只搬移路径并用已有 Clang 执行 `-###`。Ninja 补查按规范化路径与 compdb 对照、再去重批处理。不同逻辑文件继续逐个检查，Ninja 查询使用其声明的路径拼写。 [真实规则](../../tools/bolt/results/task204/archived-openmp-rule.txt) · [修复 diff](../../tools/bolt/results/task204/driver-fix.diff) · [夹具原文](../../tools/bolt/results/task204/focused.txt) · [逐项 JSON](../../tools/bolt/results/task204/focused-results.json)

[Codex 评审](../../tools/bolt/results/task204/codex-review-203.md) · [Claude Code 评审](../../tools/bolt/results/task204/claude-code-review-203.md) · [Kimi Code 评审](../../tools/bolt/results/task204/kimi-code-review-203.md) · [评审 SHA256](../../tools/bolt/results/task204/review-identities.json)

## 回放与全量验证

- 历史 G4 compdb 回放了 **21,983 条**，耗时 **29.284 秒**，Ninja 调用 **0 次**，违规 0。检查了 5,357 条主编译和 873 条运行时编译。第 6829 行有 OpenMP touch 的 `.success`，该 compdb 没有可执行兄弟输出。独立双输出夹具补齐图提取和补查路径。 [G4 回放原文](../../tools/bolt/results/task204/historical-g4.txt)
- 对另一份保留的 Tizen LLVM 完整 Ninja 清单，搬移路径后做只读图提取。23,775 条审核记录，Ninja **60 次**，耗时 **31.527 秒**。这是归档清单的提取数据，完整 QB 上两次门禁的实际耗时待构建日志核对。 [归档图原文](../../tools/bolt/results/task204/archived-graph.txt)
- 472 项测试通过，其中 469 项既有测试和 3 项新增测试。发布和测试版本各通过 Tizen RPM 4.14.1 展开 576/576、argv 8/8。四个 T/D 资产交叉用例按预期拒绝，Python 编译通过，packaging 文本非 ASCII 零命中。 [完整测试状态](../../tools/bolt/results/task204/verification.txt) · [发布矩阵](../../tools/bolt/results/task204/rpm-release/matrix.json) · [测试矩阵](../../tools/bolt/results/task204/rpm-qb/matrix.json) · [发布 argv](../../tools/bolt/results/task204/rpm-release/argv.json) · [测试 argv](../../tools/bolt/results/task204/rpm-qb/argv.json) · [资产与状态](../../tools/bolt/results/task204/series.txt) · [ASCII 清单](../../tools/bolt/results/task204/packaging-ascii.json)

三个提交沿用各自原说明，发布提交保留原 Change-Id。READY 仍只修改 manifest 状态。两个旧头保存为 `refs/retained/llvm-pgo-bolt-3b825516` 和 `refs/retained/llvm-pgo-bolt-release-33cc2b12`，每次推送的上限为 15 分钟。完整 LLVM 包构建留待 QB。 [保留引用](../../tools/bolt/results/task204/retained.tsv) · [推送前](../../tools/bolt/results/task204/remote-before.tsv) · [推送记录](../../tools/bolt/results/task204/publication.json) · [发布推送](../../tools/bolt/results/task204/push-release.txt) · [测试推送](../../tools/bolt/results/task204/push-candidate.txt)
