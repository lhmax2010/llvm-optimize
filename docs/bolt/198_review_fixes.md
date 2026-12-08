# 批次 2 外部评审修复

**结论：三份评审的 Major 已修复，静态检查和轻量夹具通过。** 发布提交为 `4638edd454fac2bd22a9f5ae3ef132a66f2f2826`，独立 READY 提交为 `d453dc75b3b328000192b588b014f7144d51d8e7`，QB 候选已更新至 `89ed499f7f41c24d0c92cd86308d8c617c5219d8`，以 `ls-remote` 核对。下次 QB 请按文末表格分别验证 T/D 的 PGO 开、关。READY 仍留在本地，等待完整包验收和基准测试。

## 提交与候选

| 项目 | 结果 |
|---|---|
| 发布系列 | 在 `d690b3a182db27ea100b574c5b31c352ffc90aef` 上压成一个提交。tree 为 `39ec1e65c0b26a3d4cf81904c50e794e4bbce5a2`，新 Change-Id 为 `If141fe3be049b084469f2343d55a486401946c78`。默认关闭 PGO，发布门禁仅接受 READY。 |
| READY | 直接基于发布提交，仅将 manifest 的默认状态由 UNQUALIFIED 改为 READY。当两项目四行没有行级覆盖时，这一行即决定它们的状态。资产不变。 |
| QB 测试提交 | 直接基于发布提交。两行变化为启用 clang_pgo 默认值，以及让状态门禁接受 UNQUALIFIED。T 或 D 仍由项目 Macros 显式传入。全部资产和映射检查沿用发布提交。 |
| 候选分支 | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`，租约为 `6b06e0a95b49faecbe305481784e7f077a0e116b`。旧提交保存在 `refs/retained/llvm-pgo-bolt-6b06e0a9`。 |
| 身份和文字门禁 | 三个提交的作者和提交者均为 Hao Lin <hao.lin@samsung.com>。packaging 全量扫描 12 个文本文件、14 个二进制资产，文本非 ASCII 0，提交说明和评论草稿的对外文本门禁零命中。 |

[提交身份](../../tools/bolt/results/task198/commits.json) · [发布提交说明](../../tools/bolt/results/task198/commit-message.txt) · [评审修复 diff](../../tools/bolt/results/task198/review-fixes.diff) · [发布文本 diff](../../tools/bolt/results/task198/release-text.diff) · [READY diff](../../tools/bolt/results/task198/ready.diff) · [QB 测试 diff](../../tools/bolt/results/task198/candidate.diff) · [候选推送原文](../../tools/bolt/results/task198/candidate-push.txt) · [远端复查](../../tools/bolt/results/task198/remote-after.tsv)

含二进制 Source 的完整 diff 在本地 `archive/task198/release.full.diff`，47,577,938 B，SHA256 `260fffff32c474476f3bd62010d49c8e88c5f57addb4e394d450745b268bd4df`。

## 逐条评审处理

| 来源 | 编号 | 处理与依据 | 对应验证 |
|---|---|---|---|
| Codex | M1 | 已修复。实际启用且选中 profile 时才检查 Ninja、审计包载荷并允许串行归档重试。关闭时 BOLT 返回原有后处理，归档转换器仅用原 4 GiB 单进程上限。 | 96 组展开和真实 shell 参数检查，空行归一化前后均保留 diff。 |
| Codex | M2 | 已修复。合并 Ninja 的 compdb、targets 和 commands 三个批量结果，统一 120 秒预算，逐编译器调用检查。主 C/C++ 编译必须有一个直接传入且正确的 profile-use，链接才允许两个相同副本。运行时边拒绝 PGO 和覆盖率参数。BOLT 重新配置后再查一次。 | 真实 Ninja 响应文件、重新配置、CMake 生成图、预处理文件、缺参数、错误路径、重复和跨 shell 命令反例。 |
| Codex | M3 | 已修复。真实路径核对 RPM 根，要求 clang 和非空类别。安装末尾记录预期路径和类型，RPM 后处理后逐文件核对并逐归档成员检查。只豁免明确列出的 compiler-rt profile provider 自身定义，其中也禁止 profile NEEDED。 | 空根、假根、不可读目录、清单不符、坏成员、意外 NEEDED、嵌套归档和对象；另抽查 194 保留 RPM。 |
| Codex | M4 | 已修复。项目、manifest 和 BOLT 模式通过参数传递，记录绑定同一 build 目录。去掉环境状态选取和隐式跳过，历史 fdata 继续按原 SHA 校验。 | 外来环境、缺失和冲突状态、相同根的不同拼写、错误根。 |
| Codex | M5 | 已修复。先检查 JSON 结构、类型、字段和重复键，再区分项目完全无行与项目有行但缺组合。所选行可覆盖 manifest 默认状态。 | 非数组、无效状态、重复对象键与重复映射、缺字段、项目缺组合和无行回退。 |
| Codex | M6 | 已修复。BOLT 校验并记录所选行的实际 SHA256、字节数及项目身份。历史模式保留原固定 SHA。 | 运行 `rewrite` 的 T/D 收据夹具，历史 SHA 正例。 |
| Codex | M7 | 已修复。Ninja 和 readelf 走同一受监督的子进程入口，保留命令诊断，失败、SIGCHLD、取消和时间上限都可见。 | 真正非零退出、继承 SIGCHLD 忽略、取消和预算耗尽，既有生命周期测试。 |
| Codex | m1 | 已修复。与 PGO 相关的 source 路径带引号，启用分支的 BOLT helper 路径同样加引号。关闭分支保持基线写法。 | 带空格的路径 4 组实际 shell 分词。 |
| Codex | m2 | 已修复。两份资产和收据一起替换，BOLT 直接使用已核对文件。诊断取所选资产大小。 | 第二份资产失败和收据写失败保留上次状态，配对复跑成功。 |
| Codex | m3 | 已修复。仅在确认 LLVM OOM 诊断时允许 SIGABRT 后重试。普通失败、裸 SIGABRT、SIGKILL 和取消不触发该重试。 | 信号分类、真实 RLIMIT_AS ENOMEM、既有转换器重试与逐字节归档比较。 |
| Codex | m4 | 已修复。说明明确写出项目宏、两类摘要和 stale 比例的验收范围。 | 发布说明、评论草稿和实际参数逐项核对。 |
| Claude Code | M1–M3 | 已修复。默认关闭时与基线一致，用显式项目宏，补齐产品 helper 的测试并修正 argv 证据分类。 | RPM 96 组、argv 8/8、跨项目独立反例、新旧测试分开统计。 |
| Claude Code | m1–m3 | 已修复。递归覆盖运行时载荷，使用显式状态，添加行级状态并以门禁诊断报告缺字段。 | 安装清单、空根及混合类型夹具、真实 RPM、行级状态测试。 |
| Claude Code | m4、m8 | 已修复。发布说明列明 compiler-rt/OpenMP、转换重试和清理行为，一个发布提交与一个仅状态提升的提交分开。 | 提交父链、作者、变化行数和文字扫描。 |
| Claude Code | m5 | 后续。PGO 的匹配质量门禁仍标记 UNKNOWN，按本次范围保留。 | 与 Ninja 使用参数检查分开。 |
| Claude Code | m6、m7 | 已修复。准备步骤支持复用同一 build 目录。包后处理清理展开的 profdata/fdata，启用脚本失败也清理其展开副本。 | 双次准备、取消、坏第二资产、packaging shell 语法。 |
| Claude Code | n1–n4、n7 | 已修复。评论草稿同时报告 T/D，明确两次 Ninja 检查分别对应哪张图，去掉 ambient BOLT 分支，注释说明 Source 编号并更新 spec 首行旧注释。 | 重新配置夹具、旧/新 SHA、展开和草稿。 |
| Claude Code | n5 | 保留现有证据格式。两个历史 provenance 区块的迁移会改变生成器与既存收据结构，选行和资产核对不依赖它们。 | 资产及行映射逐个核对。 |
| Claude Code | n6 | 保留 llvm-dis 的失败策略。当前串行重试针对已复现的转换步骤内存失败，反汇编步骤没有同类证据。 | 转换器限额、重试次数和失败路径夹具。 |
| Kimi Code | Major 1 | 已修复。默认关闭的预检和后处理均沿用基线。 | 88 组实际关闭组合的脚本对照。 |
| Kimi Code | Minor 1–2 | 已修复。realpath 比较根；缺字段给出明确诊断。 | 根的不同拼写、缺失和错根；缺字段反例。 |
| Kimi Code | Nit 1–3 | 已修复。全文件及跨块扫描 PLACEHOLDER；读嵌套归档成员和 ET_REL；BOLT 重新配置后重新核对 Ninja。 | 大于 1 MiB 的坏资产、真实 RPM、宣告依赖与 Ninja 重新配置。 |

[测试源码和工具](../../tools/bolt/results/task198/tests/) · [新增产品测试](../../tools/bolt/results/task198/review-final.txt) · [工具夹具](../../tools/bolt/results/task198/fixtures-final.txt) · [评审边界夹具](../../tools/bolt/results/task198/boundaries-final.txt)

## 展开和测试结果

| 架构 | 组合 | 实际关闭 | 实际开启 | 关闭组合的差异 |
|---|---:|---:|---:|---|
| x86_64 | 32 | 24 | 8 | build、post 逐字节一致，install 仅空行 |
| aarch64 | 32 | 32 | 0 | build、post 逐字节一致，install 仅空行 |
| armv7l | 32 | 32 | 0 | build、post 逐字节一致，install 仅空行 |
| 合计 | 96 | 88 | 8 | 无实质差异 |

每个架构都对 T/D × 4 个二元开关执行 RPM 4.14.1 展开。发布提交、QB 测试提交各验证 96 组。实际开启的 8 组通过 install/post 的 Bash 语法检查。两套提交各自的 helper argv 是 8/8；这里的八组指 x86_64 上 T/D × PGO 开关 × BOLT 开关。4 个跨项目资产用例另行标为 **EXPECTED_REJECTION**，均按预期拒绝。显式 T/D 宏优先于 `_toolchain`；未给项目宏时用基线配置，给无效值时 CMake 前退出。项目完全无行由 helper 提示后回退，存在合法项目但所需组合缺失会失败。

[发布矩阵](../../tools/bolt/results/task198/rpm-release/matrix.json) · [发布关闭项 diff](../../tools/bolt/results/task198/rpm-release/off-scriptlets.diff) · [QB 矩阵](../../tools/bolt/results/task198/rpm-qb/matrix.json) · [QB 关闭项 diff](../../tools/bolt/results/task198/rpm-qb/off-scriptlets.diff) · [发布 argv](../../tools/bolt/results/task198/rpm-release/argv.json) · [QB argv](../../tools/bolt/results/task198/rpm-qb/argv.json) · [项目宏验证](../../tools/bolt/results/task198/rpm-release/explicit-project.json)

- 既有 helper 测试 393/393、既有归档转换重试测试 5/5、新增 42/42。新增为产品 helper 测试 30 项、Ninja/CMake 与 BOLT 收据夹具 4 项、评审边界夹具 8 项。Ninja 夹具有可解析的响应文件和无输入编译边。遇到 compdb 无法对应的多输出编译规则会明确拒绝。检查期限和取消分别有反例。
- 194 保留的 D-G4 四份 RPM 的实际载荷审计通过。扫描 22 个可执行文件、15 个共享库、2 个独立对象和 46 个归档中的 1,965 个成员，违规 0。该结果是历史 RPM 样本验证。本次候选的完整 RPM 构建和基准测试仍待验收。
- 两项目的四个 Source 均通过压缩前后大小与 SHA256 核对。四个映射均在发布提交上拒绝 UNQUALIFIED，在 QB 提交上接受 UNQUALIFIED，在 READY 提交上接受 READY。直接执行 spec 展开后的 prepare 命令确认，QB 提交仍拒绝损坏资产。

[既有 helper 测试](../../tools/bolt/results/task198/legacy-final.txt) · [归档重试](../../tools/bolt/results/task198/archive-retry.txt) · [实际载荷和 RPM SHA](../../tools/bolt/results/task198/rpm-audit.txt) · [载荷清单](../../tools/bolt/results/task198/historical-rpm-inventory.json) · [状态与资产数据](../../tools/bolt/results/task198/manifest-and-status.json) · [packaging 扫描](../../tools/bolt/results/task198/packaging-ascii.json)

| 已保存的 BOLT 生成记录 | N / M / S / U / Q | R | S/N |
|---|---|---:|---:|
| T | 19654 / 164403 / 0 / 1 / 600 | 0.005088% | 0% |
| D | 19655 / 164410 / 0 / 1 / 601 | 0.005088% | 0% |

五个百分点的两项上限均保持原样。数值来自现有成对 profile 的生成记录，候选包需由 QB 重新实测。PGO 的匹配质量仍待后续验证。

[Gerrit 评论草稿](../../tools/bolt/results/task198/gerrit-comment-draft.txt)

## 下次 QB 参数

四组均用同一现有候选分支。T 的项目为 Tizen-Base-Toolchain，D 的项目为 Tizen-Base-Dev。

| 项目 | PGO | 快照和额外变更 | QB 项目 Macros |
|---|---|---|---|
| T | 开 | `tizen-base-toolchain_20261127.122133` + Gerrit 361324 | `_with_clang_pgo 1`、`llvm_pgo_project T` |
| T | 关 | `tizen-base-toolchain_20261127.122133` + Gerrit 361324 | `_without_clang_pgo 1`、`llvm_pgo_project T` |
| D | 开 | `tizen-base-dev_20261127.025007` | `_with_clang_pgo 1`、`llvm_pgo_project D` |
| D | 关 | `tizen-base-dev_20261127.025007` | `_without_clang_pgo 1`、`llvm_pgo_project D` |

若 QB 支持固定 Git revision，关闭组可直接选候选分支可达的发布提交 `4638edd454fac2bd22a9f5ae3ef132a66f2f2826`，它不含测试开关和 UNQUALIFIED 例外。若界面只能选分支头，按表使用 `_without_clang_pgo 1`，同一配置移除 `_with_clang_pgo`，已验证实际展开与关闭路径一致。
