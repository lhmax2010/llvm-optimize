# 201 · 批次 2 最终正确性修复

**结论：指定修复和静态验证已完成。用户确认当前无运行中的 QB 后，两个分支已各用指定租约更新，远端头已核对。** 发布提交为 `18fb896fbde0acd23610df369709b6c29148614a`，本地 READY 提交为 `d6e686535daf5f8bd745afbc757b54d117cd10af`，QB 测试提交为 `fb783a913ef22ddc996ab4d4e0955770be194c3c`。四组 QB 均无需设置项目 Macros。Toolchain 的 PGO+BOLT 组和无宏对照组均使用 `tizen-base-toolchain_20261127.122133` 加 Gerrit 361324 PS6。Base-Dev 的两组均使用 `tizen-base-dev_20261127.025007`。启用组用下表测试分支，对照组用发布分支。 [361324 状态](../../tools/bolt/results/task201/confirmed-keyutils.json)

## 远端状态与提交

| 用途 | 分支 | 旧头和租约 | 当前远端头 |
|---|---|---|---|
| PGO+BOLT | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | `b60cb1c092d1322e66c6cba77ab845d05fd1565c` | `fb783a913ef22ddc996ab4d4e0955770be194c3c` |
| 无宏，批次 1 | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | `75ba111088926a9c08771d30e5888d9896299041` | `18fb896fbde0acd23610df369709b6c29148614a` |

推送前已将旧头分别保存为 `refs/retained/llvm-pgo-bolt-b60cb1c0` 和 `refs/retained/llvm-pgo-bolt-release-75ba1110`。每个分支各执行一次带租约更新，之后用 `git ls-remote` 复核。 [保留引用](../../tools/bolt/results/task201/confirmed-retained.tsv) · [推送前](../../tools/bolt/results/task201/confirmed-remote-before.tsv) · [测试分支推送](../../tools/bolt/results/task201/confirmed-qb-push.txt) · [发布分支推送](../../tools/bolt/results/task201/confirmed-release-push.txt) · [推送后](../../tools/bolt/results/task201/confirmed-remote-after.tsv)

发布提交直接基于 `d690b3a182db27ea100b574c5b31c352ffc90aef`，tree 为 `36beb173de3d117a3deb57b526a48a627bae0d43`，沿用任务 200 的 `I9d7f501f2482c0fb0048a86abd9ce6206b95fd47`。READY 和测试提交分别直接基于发布提交。READY 只改 manifest 的状态行。测试提交仅加入测试用项目推断及 UNQUALIFIED 状态许可。三个提交的作者和提交者均为 Hao Lin。

[提交收据](../../tools/bolt/results/task201/commits.json) · [修复 diff](../../tools/bolt/results/task201/release-fixes.diff) · [READY diff](../../tools/bolt/results/task201/ready.diff) · [QB diff](../../tools/bolt/results/task201/qb.diff) · [首次静态验收时的远端头](../../tools/bolt/results/task201/remote-heads.tsv) · [查询时的证据历史](../../tools/bolt/results/task201/evidence-history.txt)

## 修复及对应测试

| 项 | 修复 | 核对结果 |
|---|---|---|
| 1. Clang 参数 | 按 Clang `Options.td` 的 GCC 风格选项操作数规则消费参数。只计算真正交给驱动的 profile-use。按真实输入操作数和 `-x` 决定语言，识别 `cmake -E env` 包裹的编译器。 | 评审的四个原始反例全部拒绝，分别是 `-x c++ source.S`、`-include config.S`、`-MT` 将 profile 字样当作操作数，以及 `cmake -E env` 包裹的无 profile 编译。真实汇编以及有合规 profile 参数的编译对照通过。 |
| 2. Ninja 编译图 | 读取 compdb 和全部目标清单。对 compdb 未覆盖的非 phony 目标，在现有预算内批量执行显式 `ninja -t commands -s`。规则标识为编译而 compdb 无法对应的目标直接报错。 | 评审的非默认、零输入 `opt.o` 被找到并拒绝。夹具还给该边增加第二个输出以检查共享命令的处理。历史 G4 compdb 读取 21,983 行，识别 5,357 条主编译和 873 条运行时编译，违规为零。 |
| 3. Profile provider | 针对已核验的 x86_64 provider 记录成员清单、允许的外部引用及必须在归档内解析的引用。校验未定义符号，同时保留 NEEDED 检查并拒绝额外的插桩节。 | 真实 provider 通过。将评审复现的 `__llvm_profile_unexpected_dependency` 和普通 `extra_dependency` 加入符号记录后均拒绝。加入带插桩节的归档成员也拒绝。 |
| 4. 对象复用 | 启用 PGO 使用独立的 `build-pgo`。准备步骤比对已有收据中的 profdata SHA256，变化则要求干净目录。成功打包清理展开文件时保留收据。 | 同一目录两次准备采用不同 profdata，在清理前、后均拒绝，旧对象和收据保持原样。恢复同一 profdata 可重复准备。禁用对照进入独立的批次 1 `build` 目录。 |
| 5. Manifest 状态 | 行级状态存在时必须与文档级一致，资格检查以文档状态为准。 | 两种状态不一致的方向均拒绝，包含发布与测试层的 UNQUALIFIED 文档加 READY 行反例。实际 READY 提升仍只有一行变化。 |
| 6. RPM_BUILD_ROOT | 诊断中的 actual 对应命令传入且解析后的根路径，expected 对应 RPM_BUILD_ROOT。 | 夹具逐字节比较两条不同路径的错误说明。 |
| 7. 提交说明和评论 | 写明开启时在 READY 之前设置项目宏会在 CMake 前失败、x86_64 的错误宏值即使显式关闭也拒绝，以及 ARM 不使用 PGO。 | 草稿仅用发布版本可见的验证数字及验证方式。文本通过 ASCII 和禁用词检查。 |

provider 的批准输入来自保留的 D-G4 x86_64 RPM，归档 SHA256 为 `5a10e7c21c897b032abd7d2db3850c1a2734ba071fb47f892b5d8dc4effb4b6f`。已保留的 Toolchain QB 1246202 日志第 1195 行只列 x86_64，第 12163 行只安装该架构的 profile provider。32 位 provider 未获这个例外。跨版本复用旧配方遗留的构建根时应从干净构建根开始；本次目录隔离覆盖新配方下的模式切换。

[复现结果](../../tools/bolt/results/task201/final-fixes.txt) · [历史 compdb](../../tools/bolt/results/task201/historical-graph.txt) · [发布提交说明](../../tools/bolt/results/task201/commit-message.txt) · [Gerrit 评论草稿](../../tools/bolt/results/task201/gerrit-comment-draft.txt)

## 全量轻量验证

- 发布和 QB 测试提交各通过 **576/576** 组 Tizen RPM 4.14.1 展开，各自的 helper argv **8/8**。
- 发布的 **144** 个无宏组合与批次 1 比较，允许空行及 16 组预期出现的一行提示。所有归一化后的 `%build`、`%install` 与安装后处理逐字节一致。**384** 个 ARM 扩展组合一致。x86_64 的 **48** 个无效宏用例在 CMake 前拒绝。
- 测试通过 **393** 项既有 helper、**42** 项 PGO 回归、**3** 项项目策略、**5** 项归档重试、**8** 项本轮夹具。既有测试中按新策略更新了冲突状态、复用和 provider 夹具。两项目四个交叉资产用例都按预期拒绝，四个 Source 的压缩前后大小和 SHA256 复核通过。
- packaging 文本非 ASCII 零命中。当前验证以脚本展开、单测和夹具为限，完整 RPM 构建和基准验收待 QB。原 profile 生成的 BOLT 记录为 T 和 D 的 `R = 0.005088%`、`S/N = 0%`，两项门禁仍为 5%。

[发布 576 组](../../tools/bolt/results/task201/rpm-release/matrix.json) · [发布脚本差异](../../tools/bolt/results/task201/rpm-release/fallback-scriptlets.diff) · [发布 argv](../../tools/bolt/results/task201/rpm-release/argv.json) · [测试 576 组](../../tools/bolt/results/task201/rpm-qb/matrix.json) · [测试 argv](../../tools/bolt/results/task201/rpm-qb/argv.json) · [资产和状态](../../tools/bolt/results/task201/manifest-and-status.json) · [ASCII 检查](../../tools/bolt/results/task201/packaging-ascii.json)

## 后续清单

- PGO 匹配质量门禁继续跟踪。当前 Ninja 门禁检查调用所用的 profile，质量判定仍为 UNKNOWN。
- 在 QB 审计中记录完整 LLVM Ninja 图的两次门禁耗时。历史 compdb 分析和小图夹具只覆盖部分工作。
- 另记第二轮其余建议，包括逻辑路径与 realpath 拼写、未来 ARM 项目值检查、包装器解析样式、provider 之外的空归档对照、readelf 失败日志留存与写入期间的输出上限、以及清理后单独重跑安装的恢复方式。当前若需重试已清理的 PGO 安装，从配置和 profile 准备开始。
