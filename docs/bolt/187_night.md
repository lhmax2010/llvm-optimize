# 187 · 批次 2 变基、D profile 和验证

<!-- task187-summary -->
**R 已通过并推送。** 当前候选为 `c2dadebafcfa02aef7f82635c889d77640580036`，包含 T 的两行 profile。 Q 已归档 1246202 和 1246604。 C 完成，/home 可用 515,066,503,168 B。 D STOP。 V-T PASS。 [远端核对](../../tools/bolt/results/task187/r-remote.tsv)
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

## 已完成的 QB 1246202

**三架构均通过，失败、blocked 和 unresolvable 均为 0。** 对照 1245482，x86_64 的 elfutils、keyutils、libtirpc、ncurses 和 zlib 均转为成功状态，aarch64 和 armv7l 的 libtirpc 也转为成功状态。manifest 确认 LLVM 为 `f048dbf8`，patchelf 为 `3839c407`，keyutils 为 `0a9e4351`，并包含另外四个下游修复。两个 ARM 加速包生成任务均选择并安装 `patchelf-0.16.1-2.2`。这些结果对应旧 LLVM 候选。

x86_64 的 `PGO_NINJA_CHECK` 为 0 违规（25,940 边、6,236 条编译边，其中 879 条为运行时）。`PGO_RUNTIME_CHECK` 通过（225 个归档、133 个 ELF）。`-stale-threshold=5` 下，N/M/S/U/Q 为 **19654/164403/1/1/600**，R 为 **0.010176%**，S/N 为 **0.005088%**。strip 门禁通过，`file-offset-moved` 为 #0 PT_PHDR、#7 PT_LOAD、#10 GNU_EH_FRAME，各前移 2 MiB。日志出现 `BOLT_POST_GATE_PASS`，未出现 `BOLT_GATE_FAILED`。ARM 两架构的 llvm 在其默认非 PGO/BOLT 路径下成功打包。 [QB 父任务](https://quickbuild.tizen.org/build/1246202/overview) · [发布 manifest](../../tools/bolt/results/task187/1246202-manifest.xml) · [日志与包状态](../../tools/bolt/results/task187/qb-audit.json) · [计数与程序头](../../tools/bolt/results/task187/1246202-gates.json)

## 187 修正 · 编排与本地备用提交

- Q 继续每 30 分钟单独查询，1246604 审计和证据推送与 C、D、V 并行。完整构建仍串行，顺序为 C、G1–G8-D、V-T、V-D。D 未通过时继续 V-T。C 处理全部已发布计划，每个目录在删除前重新核对身份、保留引用、挂载和 lsof。用户已通过 sudo 处理清单中的 root 残留。
- Base-Dev 局部构建目录和 Toolchain 使用同一驱动代码。差异只有两项目的 repo、已核对的 build.conf 与生成的私有根。 [入口配置对照](../../tools/bolt/results/task187/D-vs-T-launch-config.diff)
- 备用分支 `task187-t-only-fallback` 的本地提交是 `59b1d6dcbfb4a8550f43736bc3a5b7638a410ad0`。项目完全没有 profile 行时，输出 `PGO_PROFILE_FALLBACK: no manifest rows for project D; using baseline build options`，禁用 PGO 编译参数，保留原 BOLT 路径和 Source1200。项目已经有行时，缺少对应组合、摘要错误、清单不合格仍然失败。三架构 T/D 展开、8/8 argv、393/393 helper 单测、ASCII 零命中。备用分支未推送。 [备用 diff](../../tools/bolt/results/task187/t-only-fallback/fallback.diff) · [静态和负例结果](../../tools/bolt/results/task187/t-only-fallback/static-and-gates.log) · [helper 日志](../../tools/bolt/results/task187/t-only-fallback/helper-tests.log)

- G1-D 首次导出误走 GBS 的补丁模式，预备命令也使用了 GBS 的默认缓存。已停止本任务预备单元，改为原生归档导出并把缓存显式设在本任务目录。第二次预备遇到同名 transient 单元仍已加载，改用带进程编号的单元。07:52:42 PST 重新启动后，原生归档日志确认导出源为 `c2dadeba`。两次预备均未运行产品门禁。 [首次导出](../../tools/bolt/results/task187/G1-D-first-export.log) · [首次预备](../../tools/bolt/results/task187/G1-D-first-prep.log) · [单元名冲突](../../tools/bolt/results/task187/G1-D-transient-name-attempt.log)

## Base-Dev 快照核对

按 187 修正，D 已获准使用 PS7 的公开 Base-Dev 快照。四项下游修复的对照保留用于解读后续 QB。公开索引的最新项为 `tizen-base-dev_20261127.025007`，manifest 中的 LLVM 是 PS7，x86_64 的 `llvm` 和 `clang` 都是 **22.1.8-2.1**。它的四项下游 revision 正好是各项修复的直接父提交。

| 包 | 快照实际 revision | 已合入修复 |
|---|---|---|
| libtirpc | `7623cb04` | 361320 `5d861c14` |
| elfutils | `77b87fd5` | 361323 `0c7a6942` |
| zlib | `76eff23c` | 361329 `219215ee` |
| ncurses | `22e6dddb` | 361325 `2423b921` |

从 snapshot 的 `repodata/repomd.xml` 取得摘要命名的 `build.conf.gz`，核对压缩 SHA256 后解压。D 已观察配置为 9,024 B，SHA256 `8ace286a5f98f2e02a79be275a64c22a86ea2b0034174c1e293381e181ce3f6a`。D 的生成和验证均使用这份配置。T 的固定快照同时包含四项修复，clang/llvm 为 **22.1.8-2.3**。其 build.conf 为 11,448 B，SHA256 `8f201a0d58eb634e60a1f213f47fc09dfa953d9869cdc5724f326a76203587bf`。T 使用同一 82 号入口配置方式与新根目录。D 复用同一入口，只替换项目、快照、build.conf 和根目录，训练输入仍为同一组 23 项。G1-D 和 G4-D 从各自实际构建根记录 clang --version 与 rpm -qa 的包名、版本、release、架构。 [Base-Dev 公开索引](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/) · [D 快照收据](../../tools/bolt/results/task187/snapshots/D-snapshot.json) · [T 快照收据](../../tools/bolt/results/task187/snapshots/T-snapshot.json) · [Gerrit 读回](../../tools/bolt/results/task187/snapshots/downstream-gerrit.jsonl)

- V-T/V-D 若实测触发 R 或 S/N 超限，保留那次构建的 pre-BOLT clang，用同一组 23 项输入重训 BOLT，再跑固定的 5% 门禁、全量静态检查和一次包复验。只对通过本地资格验证的 profile 更新候选。编排分支的触发条件、计数夹具和静态检查通过。 [编排预检](../../tools/bolt/results/task187/toolchain-refresh-preflight.json)

<!-- task187-dynamic -->
## Q · QB 审计

### 1246202 · Successful

发布为 `tizen-base-toolchain_20261202.082256`。 [manifest](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261202.082256/builddata/manifest/tizen-base-toolchain_20261202.082256_standard.xml)

| 架构 | 失败包 | 对 1245482 的新增失败 | 1245482 失败而本轮成功状态 | llvm 包 |
|---|---|---|---|---|
| x86_64 | 0 | 0 | elfutils、keyutils、libtirpc、ncurses、zlib | succeeded |
| aarch64 | 0 | 0 | libtirpc | succeeded |
| armv7l | 0 | 0 | libtirpc | succeeded |

- aarch64 加速包记录的 patchelf 为 `patchelf-0.16.1-2.2`。 [worker 日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261202.082256/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt)
- armv7l 加速包记录的 patchelf 为 `patchelf-0.16.1-2.2`。 [worker 日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261202.082256/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt)

[门禁原文、架构名单和日志定位](../../tools/bolt/results/task187/qb-audit.json)

### 1246604 · Successful

发布为 `tizen-base-toolchain_20261202.134915`。 [manifest](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261202.134915/builddata/manifest/tizen-base-toolchain_20261202.134915_standard.xml)

| 架构 | 失败包 | 对 1245482 的新增失败 | 1245482 失败而本轮成功状态 | llvm 包 |
|---|---|---|---|---|
| x86_64 | 0 | 0 | elfutils、keyutils、libtirpc、ncurses、zlib | succeeded |
| aarch64 | 0 | 0 | libtirpc | succeeded |
| armv7l | 0 | 0 | libtirpc | succeeded |

- aarch64 加速包记录的 patchelf 为 `patchelf-0.16.1-1.12`。 [worker 日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261202.134915/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt)
- armv7l 加速包记录的 patchelf 为 `patchelf-0.16.1-1.12`。 [worker 日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261202.134915/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt)
- x86_64 的 `file-offset-moved` 程序头为 #0 0x6 0x8800000 → 0x8600000、#7 0x1 0x8800000 → 0x8600000、#10 0x6474e550 0x923909c → 0x903909c。

364463 英文结果草稿，留待用户贴入。

> QB with the MLGO update: the llvm package passed on x86_64, aarch64 and armv7l, and the x86_64 BOLT gates passed. https://quickbuild.tizen.org/build/1246604

[门禁原文、架构名单和日志定位](../../tools/bolt/results/task187/qb-audit.json)


## C · 工作区清理

计划包含 3195 个目录，du 合计 202,291,916,800 B。文件硬链接和同机占用变化使该数值与 df 增量可能不同。 [逐目录计划及佐证](../../tools/bolt/results/task187/cleanup-plan.tsv) · [root 残留](../../tools/bolt/results/task187/root-residuals.tsv) · [保留原因](../../tools/bolt/results/task187/cleanup-held.tsv)
23 个训练输入、177 个留出 TU 和 T 的原始/压缩 profile 共 204 个文件核对身份，与删除计划交集为零。 [保留项核对](../../tools/bolt/results/task187/retention-before.json)
[清理后保留项复核](../../tools/bolt/results/task187/retention-after.json)

/home 清理前 331,185,598,464 B，清理后 515,066,503,168 B，df 净变化 +183,880,904,704 B。各项目操作见逐项流水。 [逐项流水](../../tools/bolt/results/task187/cleanup-results.jsonl)
已删除 3,195/3,195 项，删除项在计划中的 du 合计 202,291,916,800 B。 [首次中止目录复核](../../tools/bolt/results/task187/cleanup-retry.jsonl)

完整构建磁盘线为 **336,578,967,135 B**，C 复核并处理全部计划目录，看门狗为 **42,949,672,960 B**。构建 MemoryMax 按页取整，先扣除 8 GiB，再封顶 20 GiB。

## D 与 V · 阶段、门禁和准入

D 状态：STOP。G2-D: /home/linhao/Toolchain/development/llvm-optimize/archive/workspace-cleanup-135/recovered-training/A/A.cpp:2:10: fatal error: 'algorithm' file not found [Base-Dev 快照和 build.conf 校验](../../tools/bolt/results/task187/snapshots/D-snapshot.json)

| 阶段 | 结论 | 耗时（秒） | MemoryMax（B） |
|---|---|---|---|
| G1-D | PASS | 1823 | 15393841152 |
| G2-D | FAIL | 25 | 15761670144 |

[G1-D 实际安装的 RPM 与 EVR](../../tools/bolt/results/task187/G1-D-bootstrap-rpms.tsv) · [实际 clang --version](../../tools/bolt/results/task187/G1-D-bootstrap-clang.txt)
V-T **PASS**。 [准入采样](../../tools/bolt/results/task187/v-t-admission.jsonl) · [门禁原文、RPM 与清理记录](../../tools/bolt/results/task187/v-t-result.json)
BOLT stale 实测 R=0.010176%，S/N=0.005088%，N/M/S/U/Q 分别为 19654/164410/1/1/600。
strip 通过，移动的段为 #0 (0x6)、#7 (0x1)、#10 (0x6474e550)。
<!-- /task187-dynamic -->

首次尝试启动专用 QB 窗口调用了本机 Chromium 包装器。该包装器会在 `/tmp/chromium-nosnap.log` 重定向输出，并自带默认 Chromium 的清理逻辑。发现后改为直接启动本任务专用的 Chromium 进程与 W 内的浏览器状态目录，后续只复用这个会话进行 QB GET。按 187 修正，以文件 birth time 对上专用单元启动时间、确认无打开句柄后删除该工作区外日志。 [删除核对](../../tools/bolt/results/task187/chromium-log-cleanup.txt)

<!-- task187-qb-next -->
**明天的 QB。** Toolchain 用 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`，候选 head `c2dadebafcfa02aef7f82635c889d77640580036`，快照 `tizen-base-toolchain_20261127.122133`。Base-Dev 用 `tizen-base-dev_20261127.025007`，待候选 head 含 D 成对映射后触发。 [Toolchain 快照依据](184_llvm_base_check.md)
<!-- /task187-qb-next -->
