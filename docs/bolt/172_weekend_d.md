# 172 · 周末配方变基与资格复核

<!-- task172-summary-start -->
## 汇总

| 步骤 | 结果 |
|---|---|
| S | PASS，四个授权分支删除并核对。本地保留四个提交。保留目标分支与历史分支见下方。 |
| 0 | 普通用户清理 10448 项、241,430,528 B，23 个保留 RPM SHA256 全部核对。/home 可用 80,721,395,712 B。 |
| R | PASS，基线 `de305f2c4de2721c7aeb5a677cd0ee32c3be505c`。一处 %install 冲突机械合并，保留 PGO 状态导出和完整的 DESTDIR 实现。三架构展开与两个 8/8 参数矩阵通过。 |
| A · G4-D | STOP，磁盘差 191,433,061,983 B，且已安装的 82 构建入口需要提权。未开始构建，T/D 匹配比例无可测分母。 |
| B · D 插桩和训练 | SKIPPED，A 未取得复用判定。 |
| C · G5–G8-D | SKIPPED，缺少 G4-D 产物。G7-D 无 R 或 S/N。 |
| D · QB 候选 | SKIPPED，D 成对文件未生成。远端目标仍为 `a752ddf8e826ab70bffe2354619a7f9977513764`。 |
| T · 合入后复核 | SKIPPED，D 未发布且磁盘不足。旧 T profile 的新基线匹配仍待实测。 |
| E · 基准测试 | SKIPPED，缺少 D 和重基线 T 的待测产物。 |
| H · 173 技能 | PASS，69/69 单测，30 个文件禁用词零命中。 [技能更新](173_skill_refresh.md) |
| G · 资源复测 | `llvm-opt-task172-disk-admission.service` 每 10 分钟采样，到 2026-11-30 07:00 PST 汇总。采样本身不构建。 |

### 需要用户处理的事项

- CPU 调节器本轮未修改。当前读取为 `performance`。周一可按此前设置恢复为 `powersave`。
- 根属主残留 10 项。可审阅 [sudo 脚本](../../tools/bolt/results/task172/sudo-clean.py) 与 [精确清单](../../tools/bolt/results/task172/sudo-residuals.json)，本机配套路径为 `/home/linhao/Toolchain/development/llvm-optimize/archive/task172/sudo-clean.py`。脚本 SHA256 `66cafbd1c1664095d5d4363917ee7c29bfedeaee8acd5d8200a0024f0ec92f82`。此轮未执行。
- 后续完整构建需要达到 272,154,457,695 B 可用空间，并使用已授权的构建环境。目标验证分支仍是旧头，D/T 的 QB 触发等待新候选。

W 可读占用 711,793,278,976 B，B 可读占用 11,397,398,528 B。/home 已用 1,787,086,942,208 B，根系统在独立设备，/home 可归属的系统目录分配 16,384 B。差额 **1,063,896,248,320 B** 为其他未遍历及不可归属占用估算，含目录权限造成的项目计量缺口与文件系统元数据。

### 目录盘点前 15 项

| 路径 | du 分配字节 |
|---|---:|
| `W/temp/night-20261103` | 57,041,887,232 |
| `W/.git` | 56,796,712,960 |
| `W/temp/rebase-359934-20261111-r6` | 55,112,548,352 |
| `W/temp/night-20261105` | 50,434,371,584 |
| `W/archive/task144` | 34,677,039,104 |
| `W/temp/arm-archive-tls-thumb-20261010` | 32,754,786,304 |
| `W/archive/task149-run` | 32,201,748,480 |
| `W/temp/keep-baselines` | 31,051,993,088 |
| `W/archive/task160` | 23,396,020,224 |
| `W/temp/runpath-fix-20261026` | 18,177,810,432 |
| `W/temp/bolt-v4-20261013` | 17,341,120,512 |
| `W/temp/fifth-review-20261111` | 17,186,467,840 |
| `W/archive/task153` | 16,857,944,064 |
| `W/archive/task148` | 13,275,926,528 |
| `B/tools` | 11,181,993,984 |
<!-- task172-summary-end -->

## S · Gerrit 分支

| 分支 | 删除前提交 | 本地留存 | 结果 |
|---|---|---|---|
| refs/heads/sandbox/lhmax2025/llvm-pgo-only-20261125 | `7a54d3ff49841eb4753453813ed68d9f2e63d405` | refs/retained/llvm-pgo-only-20261125 | DELETED |
| refs/heads/sandbox/lhmax2025/llvm-pgo-bolt-20261125 | `4080f55abfc7c48097c9bd7fdbf9334e37c661af` | refs/retained/llvm-pgo-bolt-20261125 | DELETED |
| refs/heads/sandbox/lhmax2025/llvm-361624-ps6-fixes-20261126 | `e6baffc9a84ea930d366e9574ebe8557f243578a` | refs/retained/llvm-361624-ps6-fixes-20261126 | DELETED |
| refs/heads/sandbox/lhmax2025/llvm-361624-ps7-20261126 | `de305f2c4de2721c7aeb5a677cd0ee32c3be505c` | refs/retained/llvm-361624-ps7-20261126 | DELETED |

| 其他有本项目归属证据的分支 | 提交 | 用途 | 状态 |
|---|---|---|---|
| bolt_pgo | `7b05a13744d1cf81a5e9cff22a27eb037bf1b6a8` | 361395 PS5 验证 | 已上传 |
| llvm-pgo-bolt-20261127-2 | `a752ddf8e826ab70bffe2354619a7f9977513764` | 本轮更新目标 | 进行中 |

[分支证据](../../tools/bolt/results/task172/S-retained-commits.json) · [归属证据](../../tools/bolt/results/task172/S-other-proven-project-refs.json)

[删除输出与远端核对](../../tools/bolt/results/task172/S-delete-results.json)

## 0 · 预检与清理

171 核对单元已退出且状态为 success，未发停止信号。QB 1242771 的三架构结果均已取得，x86_64 失败，aarch64 和 armv7l 成功。 [原证据](171_qb_pgo_bolt.md)

起始 /home 可用 84,442,324,992 B。旧清理脚本由 `archive/task160/run` 计算 `ARCHIVE.parent.parent`，所得为工作区内的 `archive`，与实际工作区根相差一级，因而打印 `Unexpected workspace`。实际 W、B 的 realpath 与预期一致。

逐包读取并核对了 23 个 G4 RPM 的大小与 SHA256。按同设备、不跟随软链接、realpath 白名单及 lsof 检查，删掉 3 个条目、20,480 B。台账中的 7 个已完成构建根仍有根属主内容。所有 profile、RPM、私有根和证据保留。部分 root 目录对子目录的读取返回 Permission denied，所以普通账号的 du 结果是可读取下界。

复测 /home 可用 **80,482,369,536 B**，MemAvailable **27,495,206,912 B**。G4-D 准入 **272,154,457,695 B**，差 **191,672,088,159 B**。全量 du 已启动，此处保留当时的采样，等完成后追加前 15 项与未遍历占用估算。

新脚本本次未执行。它限定到 7 个已记录路径，核对工作区、路径、设备、inode、挂载与打开文件。锁定清单 SHA256 `652f05c455843f01627d68674b7de96244630120d784eb4f27a9f499bfad7f28`。脚本和清单在 `/home/linhao/Toolchain/development/llvm-optimize/archive/task172`。默认候选用 Tizen RPM 4.14.1 跑八组合，8/8 通过。

[清理记录](../../tools/bolt/results/task172/cleanup.json) · [RPM 台账](../../tools/bolt/results/task172/G4-retained-rpms.json) · [剩余清单](../../tools/bolt/results/task172/sudo-residuals.json) · [参数分词](../../tools/bolt/results/task172/0-helper-argv-result.json) · [df 与内存原值](../../tools/bolt/results/task172/0-post-cleanup.json)

## R · 基线与配方变基

Gerrit 最新 `tizen_base` 为 `de305f2c4de2721c7aeb5a677cd0ee32c3be505c`，等于已合入的 361624 PS7。祖先检查返回 0。

1240309 与 1242771 的 x86_64 日志列出相同的 122 个构建环境包。两者均使用 libgomp 14.2.0-1.6、LLVM/Clang 22.1.8-1.6，均未在安装清单列出独立 libomp。两者的 %install 都用 BUILDROOT 路径覆盖 CMAKE_INSTALL_PREFIX，在相同位置打印同三条 libgomp/libiomp5 权限报错，然后继续执行。OpenMP 的 CMake 自定义安装代码按 `$ENV{DESTDIR}` 加配置时目录生成链接。新基线用 `DESTDIR=%{buildroot}` 安装并清理冲突链接，解决了安装路径预期与自定义规则不一致的问题，实际构建仍待测。

1240309 正常结束。1242771 的 PGO Ninja 检查 0 违规，BOLT 真实输入 8 例通过。后者实际终止点是 24717 行的 `BOLT_GATE_FAILED: strip-all changed program headers or LOAD content`，24721 行记录 %install 退出失败。该门禁与 OpenMP 安装修复分别记录。
[环境包、输出行号和原文](../../tools/bolt/results/task172/R-qb-comparison.json) · [OpenMP 安装规则 437–446 行](../../tools/bolt/results/task172/R-openmp-CMakeLists.txt#L437)

新 R 为 `8a927a7a6d6f938bf0bcedd7c3631a4ffc4f1664`，T profile 集成为 `d68736d02099d9c3cd5badc048e4ff4b02d82495`。仅有一个文本冲突，保留了配方新增的 TIZEN_PGO_STATE 导出，紧接完整的基线 DESTDIR 安装和链接清理。其余提交自动合并。两次重放没有产生额外树变化，其中一个原为树不变的记录提交，一个是 R 已包含的参数分隔修复。基线相对 R 只增加批次 2 的开关、Source、门禁、转换器重试，及两个 runtime CMake 排除块。基线的 build-id、DESTDIR、shebang 修复和打包清单保留。

基线、R 和集成提交的 x86_64、aarch64、armv7l 展开全部通过。R 与集成提交各自 8/8 参数检查通过，技能 64/64 单测通过。静态 argv 可以验证 D 的 project 参数，尚待 D 产物才能验证双项目 manifest 的实际映射。

[变基收据](../../tools/bolt/results/task172/rebase-replay.jsonl) · [冲突原文](../../tools/bolt/results/task172/conflict-14afe1db411f.diff) · [R 的 spec diff](../../tools/bolt/results/task172/R-base-to-recipe-spec.diff) · [技能测试](../../tools/bolt/results/task172/R-skill-tests.log)

## 构建准入与未执行原因

用户给出的峰值 P 为 222,650,722,030 B。完整包构建阈值是 ceil(P × 1.15) + 15 GiB，即 272,154,457,695 B。构建项目内部保持原配置，周末无额外磁盘预留。其余独立核对使用静态证据，不启动构建或 benchmark。

82 入口的 GBS 后端实际构造 `sudo /usr/bin/build`（/usr/bin/depanneur:2048）。直接非特权 UID 映射返回 `unshare: write failed /proc/self/uid_map: Operation not permitted`。单 UID 的 bwrap 命名空间可建立，内层 root 只映射本机 UID 1000，运行该构建入口默认的 abuild UID 399 时报 `setpriv: setresuid failed: Invalid argument`。用户规则禁止宿主提权。 [探测原文](../../tools/bolt/results/task172/G-gbs-runtime-probe.txt)任务单元只采样磁盘与内存。此限制独立于磁盘条件。

历史 T 的本机 G4 构建约 133 分钟。保留的两个本机 G4 日志及对应通过的 QB 日志均未输出可计数的 PGO mismatch 警告，分母缺失，不能写成 0%。准备使用的 T profdata 为 52,530,416 B，SHA256 `39171c4a5fcb6166ac86d6d47ad16c7890527a73e66c26f035fb910288f496aa`。
依据既有阶段测量，若资源和构建方式满足，G4 后的 G5 需预留完整 BOLT 工具编译及重链时间，G6 约 6 分钟、G7 约 3 分钟、G8 约 1 分钟。D 自采样条件触发时另需一次插桩构建、训练及 G4-D 重建。当前未给出实际开工时间。

预检 S 的第一次本地历史全量复制在 120 秒超时，改用已验证的本地对象引用和两个精确远端分支的浅获取后完成。分词预检最初报 spec/helper 目录不一致，后以同一 Git 提交提取到同一目录并更换输出目录，最终通过。R 的唯一冲突原文已附。涉及另一项目的远端分支不在保留候选表。旧混合链接分支只读登记，归属依据为本项目 `docs/STATUS.md` 的创建记录和既有验证报告。


| 重阶段 | 本轮计划磁盘线 | 历史耗时参照 |
|---|---:|---|
| A G4-D、B 可能的第二次 G4-D、T G4-T | 272,154,457,695 B | T 约 133 分钟每次 |
| B 如需 D 插桩、训练、合并 | 272,154,457,695 B（启动重链的总线） | T 分别 61 分 47 秒、4 分钟、13 秒 |
| C/T G5 | 272,154,457,695 B | 历史 BOLT 工具编译 418 秒，完整重链另计 |
| C/T G6–G8 | 272,154,457,695 B（启动重链的总线） | T 分别 370、155、50 秒 |

若首次完整构建达到准入，MemoryMax 计划取 MemAvailable 减 2 GiB 后按页取整并封顶 24 GiB。完整构建采用 6/6/1、4/4/1、2/2/1 对应 20 GiB、14 GiB、10 GiB 下限。BOLT 插桩固定一个线程，按首选或回退档的历史实测线再核对。当前观测只用于规划。

[磁盘清单](../../tools/bolt/results/task172/0-disk-inventory.tsv) · [磁盘统计](../../tools/bolt/results/task172/0-disk-summary.json) · [现有 T 日志与匹配口径](../../tools/bolt/results/task172/A-T-historical-profile-diagnostics.json) · [目标分支](../../tools/bolt/results/task172/G-target-ref.tsv) · [磁盘监测](../../tools/bolt/results/task172/G-disk-admission.jsonl)

两处历史夜间构建根仍保留，因为既有报告直接引用其中的原始 RPM、DWARF 和工具。额外发现的文件夹与已保留产物的依赖未逐文件解除，均未列为可删项。 [补充盘点](../../tools/bolt/results/task172/0-other-large-trees.tsv)

同版本本地缓存 RPM 的文件清单显示，libgomp 提供 `/usr/lib64/libgomp.so.1 → libgomp.so.1.0.0` 及其目标文件。缓存的 llvm 中有 `/usr/bin/llvm-ar` 与 `/usr/bin/llvm-config`，libllvm 中有 `/usr/lib64/libLLVM.so → libLLVM.so.22.1` 与其目标。两份 QB 日志本身没有附构建依赖 RPM 的文件清单或 SHA，缓存包只作为同 EVR 的内容旁证。 [指令和原文](../../tools/bolt/results/task172/R-local-compare-rpms.json)

## 周末截止复测

2026-11-30T07:00:00.003238-08:00，/home 可用 122,524,131,328 B，MemAvailable 26,275,364,864 B，磁盘差额 149,630,326,367 B。监测每 10 分钟采样，最高、最低可用值与时间均见 JSONL。82 号构建入口仍需宿主提权，本轮未启动构建。 [全部采样](../../tools/bolt/results/task172/G-disk-admission.jsonl)
