# 200 · 默认启用 Clang PGO，由项目宏选取 profile

**结论：发布版本在 x86_64 默认打开 clang_pgo 开关，由显式项目宏选取 T/D 的成对 profile。无宏时走批次 1。** 新发布提交为 `75ba111088926a9c08771d30e5888d9896299041`，独立 READY 提交为 `9ab093ae0f10052e099b28c3a974ffcd52e39fd9`。QB 测试分支 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` 指向 `b60cb1c092d1322e66c6cba77ab845d05fd1565c`，QB 发布对照分支 `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` 指向发布提交 `75ba111088926a9c08771d30e5888d9896299041`。两个远端分支均已核对。

## 发布逻辑

- 发布树在 `d690b3a182db27ea100b574c5b31c352ffc90aef` 上压成一个提交，tree 为 `3b8b1c6b2b0b281abcd6976a518ff7940015e7ad`，新 Change-Id 为 `I9d7f501f2482c0fb0048a86abd9ce6206b95fd47`。发布、READY、QB 测试提交均由 Hao Lin 创建。
- x86_64 的 PGO 路径只使用 `llvm_pgo_project=T|D`。当开关实际启用但项目宏缺失时，输出一行 `PGO_PROFILE_FALLBACK: llvm_pgo_project is not set; using baseline build options`。此路径跳过成对 profile 的解包、PGO 编译参数、Ninja/运行时检查和 PGO 专用归档重试。批次 1 的 BOLT 步骤继续使用原来的 profile。
- x86_64 显式提供无效项目值时，在 CMake 前退出并提示值应为 T 或 D。显式关闭有效项目的 PGO 使用 `--define '_without_clang_pgo 1'`。ARM 的选项及脚本沿用基线。
- 配置 T 或 D 后，选中项目的 manifest 行缺失、所需组合缺失、行重复或资产损坏均在 CMake 前失败。发布只接受 READY，UNQUALIFIED 的诊断提示先完成包和基准测试资格验证。READY 提交只改 manifest 一行，留在本地。
- QB 测试提交在没有项目宏且 PGO 适用时，从 bootstrap 前的 `_toolchain` 选项目，clang 选 T，其余选 D。显式值优先。另有一行把状态检查扩展到 UNQUALIFIED，资产校验与其他门禁按发布逻辑执行。这两处只在 QB 测试提交中。
- HQ 部署时给 Tizen-Base-Toolchain 的项目 Macros 加 `%llvm_pgo_project T`，给 Tizen-Base-Dev 加 `%llvm_pgo_project D`，并使用已完成资格验证的 READY manifest。其他项目沿用无项目宏的配置。

[提交身份](../../tools/bolt/results/task200/commits.json) · [发布改动](../../tools/bolt/results/task200/release-fixes.diff) · [READY diff](../../tools/bolt/results/task200/ready.diff) · [QB 专用 diff](../../tools/bolt/results/task200/qb.diff) · [提交说明](../../tools/bolt/results/task200/commit-message.txt) · [Gerrit 评论草稿](../../tools/bolt/results/task200/gerrit-comment-draft.txt)

## 验证

RPM 4.14.1 对发布和 QB 测试提交各展开 576 组。每套覆盖三架构、T/D 两套工具链配置、四种项目宏值、384 组显式开关组合，以及 192 组省略 PGO 开关的默认值组合。

| 核对 | 发布 | QB 测试 |
|---|---:|---:|
| 展开通过 | 576/576 | 576/576 |
| 实际进入 PGO 路径 | 32 | 48 |
| x86_64 无效宏在 CMake 前拒绝 | 48 | 48 |
| ARM 与批次 1 脚本等价 | 384 | 384 |
| 无项目宏、实际走批次 1 | 144 | 128 |
| 出现发布的英文提示 | 16 | 0 |
| helper argv | 8/8 | 8/8 |

发布的 144 个无宏组合含全部 96 个既有显式开关组合和 48 个默认值组合。原始 diff 显示 16 个适用组合多出预期的一行提示。去掉这条提示和空行后，所有无宏组合的 `%build`、`%install` 及安装后处理逐字节匹配批次 1。同样核对了其他有效关闭组合。QB 默认值用例验证了未定义项目宏时 clang 工具链走 T、未定义工具链宏走 D，并对显式交叉配置验证了显式值优先。

[发布矩阵](../../tools/bolt/results/task200/rpm-release/matrix.json) · [发布原始差异](../../tools/bolt/results/task200/rpm-release/fallback-scriptlets.diff) · [发布 argv](../../tools/bolt/results/task200/rpm-release/argv.json) · [QB 矩阵](../../tools/bolt/results/task200/rpm-qb/matrix.json) · [QB 原始差异](../../tools/bolt/results/task200/rpm-qb/fallback-scriptlets.diff) · [QB argv](../../tools/bolt/results/task200/rpm-qb/argv.json)

- 既有 helper **393/393**、198 的 PGO 测试 **42/42**、新增项目策略测试 **3/3**、归档重试 **5/5**。198 的一项「显式项目无行则回退」用例改为验证当前要求的「显式项目无行必须拒绝」。新增测试执行展开后的真实 shell 命令，覆盖无宏通知、T/D 无行及所需组合缺失、QB 推断和显式值优先。
- 四个资产的压缩前后字节数和 SHA256 均通过，四个 T/D 交叉资产用例均按预期拒绝。发布层四个映射拒绝 UNQUALIFIED，QB 层四个映射接受 UNQUALIFIED，READY 层四个映射接受 READY。重复和坏资产路径仍拒绝。
- packaging 扫描包含 12 个文本文件和 14 个二进制资产，非 ASCII 文本零命中。提交说明与评论草稿的对外禁用词零命中。本次仅执行静态与轻量验证，完整 QB 构建和基准测试待验收。

[既有 helper](../../tools/bolt/results/task200/legacy.txt) · [PGO helper](../../tools/bolt/results/task200/helper.txt) · [产品夹具](../../tools/bolt/results/task200/product-fixtures.txt) · [边界夹具](../../tools/bolt/results/task200/boundaries.txt) · [项目策略](../../tools/bolt/results/task200/policy.txt) · [转换器](../../tools/bolt/results/task200/archive-retry.txt) · [状态与资产](../../tools/bolt/results/task200/manifest-and-status.json) · [ASCII 扫描](../../tools/bolt/results/task200/packaging-ascii.json)

| 现有 profile 生成记录 | N / M / S / U / Q | R | S/N |
|---|---|---:|---:|
| T | 19654 / 164403 / 0 / 1 / 600 | 0.005088% | 0% |
| D | 19655 / 164410 / 0 / 1 / 601 | 0.005088% | 0% |

两个 5% 阈值沿用。表中数值来自现用 profile 的生成记录，QB 包构建的实测值另待核对。

## 四组 QB 参数

QB 无需设置项目 Macros。两条分支分别提供启用组与无宏对照组。2026-12-08 只读查询确认 keyutils 变更 361324 仍为 NEW，最新 PS6 为 `cff56ce20c494f2728bb1da606c75230a54cefb5`，因此两组 Toolchain 都加该变更。 [Gerrit 361324](https://review.tizen.org/gerrit/c/platform/upstream/keyutils/+/361324) · [状态收据](../../tools/bolt/results/task200/keyutils.json)

| QB 项目 | 试验组 | 分支 | 快照与额外变更 |
|---|---|---|---|
| Tizen-Base-Toolchain | PGO+BOLT | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | `tizen-base-toolchain_20261127.122133` + 361324 |
| Tizen-Base-Dev | PGO+BOLT | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | `tizen-base-dev_20261127.025007` |
| Tizen-Base-Toolchain | 无宏，批次 1 | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | `tizen-base-toolchain_20261127.122133` + 361324 |
| Tizen-Base-Dev | 无宏，批次 1 | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | `tizen-base-dev_20261127.025007` |

原候选头 `89ed499f7f41c24d0c92cd86308d8c617c5219d8` 已保存为本地 `refs/retained/llvm-pgo-bolt-89ed499f`。候选分支用指定租约更新一次，发布对照分支已新建，待 QB 结束后清理。 [候选推送输出](../../tools/bolt/results/task200/candidate-push.txt) · [对照分支推送输出](../../tools/bolt/results/task200/release-push.txt) · [远端头复核](../../tools/bolt/results/task200/remote-after.json)
