# 202 · 用 Clang 驱动核对 Ninja 的 PGO 参数

**结论：驱动门禁和静态验证全部通过，两个 QB 分支已按指定租约更新并经 `git ls-remote` 核对。** 发布提交 `ada4be696e5d4553d592f5cf8ecadf31b8522a81`（发布分支头），READY 提交 `3c113c1652788ce6f6d73927a350bc0a8e9a0bc8`（本地），QB 测试提交 `be219ef577ad4e18e30c196de711c601846ec3dd`（测试分支头）。四组 QB 无需设置项目 Macros。T 的测试和发布对照均用 `tizen-base-toolchain_20261127.122133`，加 Gerrit 361324 PS6（201 核对时为 NEW）。D 的两组均用 `tizen-base-dev_20261127.025007`。测试组启用 PGO+BOLT，发布对照组按无宏的批次 1 路径构建。 [远端核对](../../tools/bolt/results/task202/remote-after.tsv) · [361324 上次查询](../../tools/bolt/results/task201/confirmed-keyutils.json)

| 项目 | 模式 | 分支 | 快照 / 额外变更 |
|---|---|---|---|
| Tizen-Base-Toolchain | PGO+BOLT | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | `tizen-base-toolchain_20261127.122133` + 361324 PS6 |
| Tizen-Base-Toolchain | 无宏对照 | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | `tizen-base-toolchain_20261127.122133` + 361324 PS6 |
| Tizen-Base-Dev | PGO+BOLT | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | `tizen-base-dev_20261127.025007` |
| Tizen-Base-Dev | 无宏对照 | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | `tizen-base-dev_20261127.025007` |

## 门禁修改

- 移除手写 Clang 选项表。按 Ninja 行提取驱动、参数、工作目录和已支持包装器的环境，直接运行同一个 Clang 的 `-###`。主 C/C++ 编译须产生一条 `-cc1`，其唯一的 `-fprofile-instrument-use-path=` 必须逐字节匹配绝对路径。运行时编译和链接拒绝 profile 或插桩选项。驱动错误、编译行没有 `-cc1` 或出现多条 `-cc1` 均拒绝。
- Clang 会折叠重复的编译 profile 选项，非 LTO 链接也可能不打印这些选项。遇到歧义时，第二次驱动调用用独立未知选项替换候选 token。驱动报为未知选项的 token 是独立选项，被消费为其他参数的 token 不计入。主编译只接受一份，链接允许同路径最多两份。仍检查 LTO 实际输出使用的 profile 路径。
- 门禁在配置后运行。已由 Ninja 声明、尚未生成的输入采用相同后缀的临时空文件供驱动判断类型。未声明的缺失输入保留驱动错误。两条 compiler-rt 可选目标在树内 Clang 尚未生成时，用 CMake 配置的构建 Clang 做驱动检查。树内驱动存在时直接使用它。主编译不会走这条替代路径。
- Ninja 图提取和驱动调用共用 120 秒时限，最多四个 worker。完全一致的编译器、参数、工作目录和环境只探测一次，结果逐行核对，覆盖已枚举到的非默认目标。

发布层相对 201 只改 `packaging/clang-bolt-helper.py` 和提交说明中的验证措辞，沿用 Change-Id `I9d7f501f2482c0fb0048a86abd9ce6206b95fd47`。READY 层只改一行 manifest 状态。测试层沿用项目推断和 UNQUALIFIED 状态许可。 [产品 diff](../../tools/bolt/results/task202/driver-fix.diff) · [提交说明](../../tools/bolt/results/task202/commit-message.txt) · [提交收据](../../tools/bolt/results/task202/commits.json) · [READY diff](../../tools/bolt/results/task202/ready.diff) · [QB diff](../../tools/bolt/results/task202/qb.diff)

## 真实驱动反例

Tizen clang 22.1.8 的 SHA256 为 `beac093635587e0496a99bd042147a029549c84d49a5c0b694a2145d6c2d2642`。201 的旧门禁在 `-fdebug-compilation-dir -fprofile-instr-use=/p` 复现了 1 条被计为使用 profile、0 违规。修复后的门禁拒绝评审列出的全部 13 条原式。第一列用原式的 `/p`，第二组对照替换为真实 profdata，可分辨操作数消费、驱动错误和真实 profile-use。 [旧门禁原文](../../tools/bolt/results/task202/review-before.txt) · [真实驱动和门禁原文](../../tools/bolt/results/task202/test_driver_gate.txt)

| 选项 | 原式 `-fprofile-instr-use=/p` | 用有效 profdata 作对照 |
|---|---|---|
| `--undefine-macro` | 拒绝 | 驱动接受，未生成 profile-use，门禁拒绝 |
| `-ccc-install-dir` | 拒绝 | 驱动接受，未生成 profile-use，门禁拒绝 |
| `-dwarf-debug-producer` | 拒绝 | 驱动接受，并生成 profile-use |
| `-fdebug-compilation-dir` | 拒绝 | 驱动接受，未生成 profile-use，门禁拒绝 |
| `-fexperimental-openacc-macro-override` | 拒绝 | 驱动接受，未生成 profile-use，门禁拒绝 |
| `-fmodule-implementation-of` | 拒绝 | 驱动接受，未生成 profile-use，门禁拒绝 |
| `-force-rootsig-ver` | 拒绝 | 驱动报错 |
| `-gen-cdb-fragment-path` | 拒绝 | 驱动接受，未生成 profile-use，门禁拒绝 |
| `-internal-externc-isystem` | 拒绝 | 驱动报错 |
| `-isystem-after` | 拒绝 | 驱动接受，未生成 profile-use，门禁拒绝 |
| `-mlink-bitcode-file` | 拒绝 | 驱动报错 |
| `-opt-record-format` | 拒绝 | 驱动接受，并生成 profile-use |
| `-record-command-line` | 拒绝 | 驱动报错 |

其余反例包括原 `-MT`、显式 `-x c++`、`-include`、包装器、非默认编译边、重复编译参数、三个链接副本、路径错误、运行时选项、无 `-cc1` 与多 `-cc1`。正例覆盖正常编译、Ninja 展开响应文件、两个相同链接参数、仅汇编和运行时不插桩。 [本轮 8 项](../../tools/bolt/results/task202/test_driver_gate.txt) · [201 的 8 项回归](../../tools/bolt/results/task202/test_final_fixes.txt)

## 耗时与全量静态验证

历史 Toolchain G4 的 compilation database 回放耗时 **22.961 秒**。共 21,983 条记录，完成 6,448 个唯一驱动命令的核对，5,357 条主编译和 873 条运行时编译通过，违规为 0。回放在隔离目录重建了已清理的输入路径，使用真实 Tizen Clang、实际 profdata 和历史参数，只规划命令。实际 QB 中完整 Ninja 图提取加两次门禁的耗时仍待记录。 [G4 回放原文](../../tools/bolt/results/task202/historical-g4.txt)

| 验证 | 结果 | 证据 |
|---|---|---|
| 既有 helper | 393/393 | [测试原文](../../tools/bolt/results/task202/legacy-helper.txt) |
| 既有 PGO 回归、项目策略、归档重试、201 夹具、新增驱动夹具 | 42/42、3/3、5/5、8/8、8/8 | [门禁](../../tools/bolt/results/task202/test_pgo_review.txt) · [产品](../../tools/bolt/results/task202/test_product_fixtures.txt) · [边界](../../tools/bolt/results/task202/test_review_boundaries.txt) · [策略](../../tools/bolt/results/task202/test_default_policy.txt) · [重试](../../tools/bolt/results/task202/test_archive_retry_existing.txt) · [201](../../tools/bolt/results/task202/test_final_fixes.txt) · [202](../../tools/bolt/results/task202/test_driver_gate.txt) |
| Tizen RPM 4.14.1 | 发布 576/576，测试 576/576。发布 144 个无宏组合归一化后与批次 1 一致。允许空行及 16 组预期提示。 | [发布](../../tools/bolt/results/task202/rpm-release/matrix.json) · [测试](../../tools/bolt/results/task202/rpm-qb/matrix.json) · [无宏脚本 diff](../../tools/bolt/results/task202/rpm-release/fallback-scriptlets.diff) |
| 参数分词 | 两套各 8/8 | [发布](../../tools/bolt/results/task202/rpm-release/argv.json) · [测试](../../tools/bolt/results/task202/rpm-qb/argv.json) |
| T/D 资产与状态 | 四个资产压缩前后身份通过，四个交叉用例均拒绝 | [原文](../../tools/bolt/results/task202/series.txt) · [逐项结果](../../tools/bolt/results/task202/manifest-and-status.json) |
| Python 编译与包装文本扫描 | 两套均通过，packaging 文本非 ASCII 0 | [扫描清单](../../tools/bolt/results/task202/packaging-ascii.json) |

旧头分别保存为 `refs/retained/llvm-pgo-bolt-fb783a91` 和 `refs/retained/llvm-pgo-bolt-release-18fb896f`。完整 LLVM 构建与 QB 资格验证待这四组 QB。 [保留引用](../../tools/bolt/results/task202/retained.tsv) · [推送前](../../tools/bolt/results/task202/remote-before.tsv) · [测试分支推送原文](../../tools/bolt/results/task202/push-qb.txt) · [发布分支推送原文](../../tools/bolt/results/task202/push-release.txt) · [推送后](../../tools/bolt/results/task202/remote-after.tsv)
