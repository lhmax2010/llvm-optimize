# 227 · PGO 匹配度全量测量与维护收尾

## 一、C1 pgo_match 阶段 2

**Toolchain（T）完成 5,332/5,332 条 profile-use TU，mismatch_weight 为 1.21647623%。** 热点负例在同一个 TU 上重编，分子增加 1,047,938,106。

使用合入提交 `67192b4ef0f409fe1853cb4f503f40ac4acebda0` 的源码和 PS2 T profile。从 Toolchain QB 1255392 的 G4 工作日志提取初始 CMake 参数，使用同一快照、同一 129 个软件包、相同的路径布局和 MLGO 校验资产。私有构建根用该快照的 RPM payload 重建。CMake 只额外开启 compdb 输出。Ninja 和 CMake 的 compdb 中共有 5,357 个带 profile 的对象目标，有序参数一致，差异限于 Ninja 自带的 depfile 参数。用 Ninja 默认 `all` 的命令闭包，以及合入前的验证 QB 和合入后正式构建中第一次 `ninja -d keeprsp -j 6` 的实际对象日志交叉核对，G4 实际编译的集合均为同一 5,332 条。其余 25 条不计入指标，其中两条可选 Clang fuzzer 边在本地扩展试编时因 `uint8_t` 未声明而失败，产品 G4 不执行它们。 [闭包、25 条额外边和两条失败原文](../../tools/bolt/results/task227/T-g4-scope.json)逐 TU 将对象导向临时文件，解析日志后删除对象。 先生成必需的头和源文件。confusables 生成工具的引导链接复用同一快照的 libLLVM，以避免预先构建整个 LLVM 动态库，正式 TU 的参数不变。 [Ninja 和编译器核对](../../tools/bolt/results/task227/T-graph.json) · [CMake argv](../../tools/bolt/results/task227/T-cmake-argv.json) · [按对象保存的完整 Ninja 计划](../../tools/bolt/results/task227/T-plan.json.gz) · [引导链接差异](../../tools/bolt/results/task227/T-confusable-bootstrap.json)

编译器为快照 `tizen-base-toolchain_20261127.122133` 中的 `clang-22.1.8-2.3.x86_64`，SHA256 `238f95b0f5d9c0ffb50cf99f2d2c495add9566936bed54285ad709d5b5f9a67e`。同一快照的 llvm-profdata 可读取完整 T profdata（indexed IR PGO 格式 13，IR 标志位已置位），Clang 实际成功消费该文件。 原始文件 SHA256 `39171c4a5fcb6166ac86d6d47ad16c7890527a73e66c26f035fb910288f496aa`。

| 指标 | T |
| --- | ---: |
| 计划 / 尝试 / 成功 | 5,332 / 5,332 / 5,332 |
| 失败 TU | 0 |
| 诊断覆盖存在缺口的成功 TU | 0 |
| profile 函数条目（按名称去重） | 176,633 |
| 唯一匹配函数 | 176,225 |
| 唯一 hash 错配函数 | 408 |
| 唯一 missing-function | 141,133 |
| missing-function 观察次数 | 188,480 |
| missing-function 的 profile 计数和 | 0 |
| 已观察错配的 profile 计数（分子） | 1,481,937,968 |
| profile 总计数（分母） | 121,822,188,314 |
| 完整 mismatch_weight | 1.21647623% |
| 已观察的错配计数下界 | 1.21647623% |
| 未在已判定 TU 中观察的 profile 函数 / 计数 | 0 / 0 |
| 未观察的 profile 计数占总计数 | 0.00000000% |
| 跨 TU 同名且有混合查找结果 | 155 |

分母是每个 PGO 名的 IR block counters 之和。同名跨 CFG hash 取最大权重。跨 TU 的 COMDAT/inline 使用一次权重，只要观察到一次 mismatch 就记为错配。静态符号保留文件前缀。missing-function 表示查找未得到记录，计数权重为零。两者与「profile 中有记录但未在本次编译中观察到」分开。使用阶段 1 的解析器，逐 TU 读取 `-pgo-warn-missing-function`、`-no-pgo-warn-mismatch=false`、`-no-pgo-warn-mismatch-comdat-weak=false` 诊断，用 `-print-after=pgo-instr-use -print-module-scope` 中的函数入口元数据确认正向匹配，不能把没有警告当成匹配成功。 [阶段 1 验证](222_night.md) · [全量统计和失败明细](../../tools/bolt/results/task227/T-summary.json) · [逐 TU JSONL](../../tools/bolt/results/task227/T-per-tu.jsonl.gz) · [诊断原文](../../tools/bolt/results/task227/T-warning-excerpts.jsonl.gz) · [分类与去重结果](../../tools/bolt/results/task227/T-outcomes.json.gz) · [按函数的原始 profile 权重](../../tools/bolt/results/task227/T-profile-weights.json.gz) · [独立复算回执](../../tools/bolt/results/task227/validation.json)

参考 QB 首轮 Ninja 从 117 秒到 3,264 秒进入 BOLT 交接，去掉正式链接但计入诊断 I/O，预估本地测量约 40–90 分钟。启动时预估独立工作根、生成文件和压缩证据增量在 20 GiB 以内、2–4 个编译进程用约 4–8 GiB 内存，磁盘准入线为 64,424,509,440 B。磁盘最低可用 134,879,371,264 B。低于 42,949,672,960 B 的看门狗只终止本任务 worker。调度为 CPUQuota 800%、Nice 10、idle I/O 和 swap 关闭。应用的 MemoryMax 依每次 MemAvailable 采样减去 8 GiB、上限 20 GiB 按页取整。观测 cgroup 内存峰值 3,957,624,832 B，没有因资源准入等待，也没有 cgroup OOM 或磁盘看门狗触发。从首次准入到最后资源采样约 3013 秒，包含配置、轻量生成工具和中途保留检查点的续跑。最后一次 worker 使用 4 个并行编译进程。最后一次 worker 用时 2,086.436 秒，所有已记录 TU 累计 9,885.898 秒。逐 TU 秒数 P50 1.3893、P90 3.5318、P95 4.534、P99 9.0062，最短 0.0152，最长 31.3573。 [资源时间线](../../tools/bolt/results/task227/T-resources.jsonl) · [最后一次启动设置](../../tools/bolt/results/task227/T-worker-settings.json) · [任务驱动归档](../../tools/bolt/results/task227/measurement-recipe.tar.gz)

热点负例选中 `llvm/lib/IR/Metadata.cpp`（按该 TU 的已匹配函数总权重排名第 1，选中函数 `_ZN4llvm23ReplaceableMetadataImpl11getIfExistsERNS_8MetadataE`，其权重 1,047,938,106）。只在临时副本注入一个 volatile 条件分支，并以原路径只读挂载该副本，重编同一 TU（5.7822 秒）。错配观测值从 1,481,937,968/121,822,188,314 变为 2,529,876,074/121,822,188,314，权重由 1.21647623% 变为 2.07669564%。目标函数的预期增量为 1,047,938,106，实际总新增 1,047,938,106，其他受影响符号见证据。 [负例、原始告警与源文件摘录](../../tools/bolt/results/task227/T-negative.json)

**阈值建议仅供继续收集数据。** 用资源相近的重复运行和另一个发布版本校准前，可暂把 T 配置的候选线设为 1.65%。完整测量 ≤ 1.65% 候选 READY，超出则标为候选 STALE 并复核。该值位于本次同源基线 1.21647623% 与一个已知 CFG 改动 2.07669564% 之间。只有编译与诊断覆盖完整时才可应用，并且需要更多真实变更验证冷热样本、跨版本稳定性及误报率。未纳入任何产品文件。

D 全量复测安排到下一晚（2026-12-12 PST）。本次只分配了一个完整测量窗口，未另起第二轮全量编译。当前结果仅代表 T 配置。

已清理本任务临时对象、构建根和可按摘要重新下载的 T 输入 RPM，清理前后可用空间增加 5,976,899,584 B。原始诊断与检查点仍保留在任务证据目录。 [清理回执](../../tools/bolt/results/task227/cleanup.json)

## 二、嵌套 libc++ 子图门禁设计

设计已定稿。它规定子图配置完成后、编译开始前运行 Clang 驱动探针，并绑定到启用 libc++ / libc++abi 的同一变更。验证必须真正生成 TSan、MSan 和 Fuzzer 的 libc++ 子图，覆盖编译、链接、缺图、路径、超时和重配的负例，并按部分链接记录核查最终 libFuzzer 归档。本次只交付设计。 [设计文档](227_nested_libcxx_design.md)

## 三、Base-Dev 基准准备

已从 QB 1255391 对应的公开 RBS 成果库下载 5 个 x86_64 RPM。源码 manifest 指向 PS2 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`，工作日志选用 D profdata 和 fdata。下载内容逐个与经校验的 primary metadata 对照，再计算 SHA256。RPM 保存在本任务的 `local/benchmark/`。 [QB 1255391](https://quickbuild.tizen.org/build/1255391) · [成果库](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261210.124334/repos/standard/packages/x86_64/) · [五个 RPM 的完整摘要](../../tools/bolt/results/task227/base-dev-1255391-rpms.json) · [RPM 文件头](../../tools/bolt/results/task227/base-dev-rpm-headers.tsv)

| RPM | SHA256 |
| --- | --- |
| clang-22.1.8-3.2.x86_64.rpm | `64c82c653d3f6c940573bdbfcda91343d3ec13b8bfa504b79474bfb70b3dd8f7` |
| clang-devel-22.1.8-3.2.x86_64.rpm | `fa8e25796bb81370661c6ab71ba3178f24235464fd2c6fda8d2955899248627a` |
| libllvm-22.1.8-3.2.x86_64.rpm | `45ab5dabecc995b38cb1ae11d90ddc7ca44e93cd0d6d9a3a3bd4cfb50091050a` |
| llvm-22.1.8-3.2.x86_64.rpm | `9c3e40347451896be7f829c4b00c0405f17e234042eb31d4e62b5cbb0809c1` |
| llvm-devel-22.1.8-3.2.x86_64.rpm | `f0bb31b0e45d0d94f2a28c87a1c50e1370b44781242a2aec44e1e3e16d8061cc` |

168 清单中 **177/177** 个留出 TU 可读且 SHA256 一致，单线程子集 **30/30** 也完全一致。本次没有测量。 [语料核对](../../tools/bolt/results/task227/benchmark-corpus.json) · [168 受控规程与输入](168_benchmark_controlled.md)

| 对照 | 来源 | 已核实的可比性和成本 |
| --- | --- | --- |
| 可立即下载的仅 BOLT 对照 | Base-Dev QB 1252647，快照 `tizen-base-dev_20261127.025007`，LLVM `5ad2a9f7b61f5471d19090751fe764d7b1b513a9`，RPM 22.1.8-3.1 | 工作日志记录未设置项目宏并切入 baseline，BOLT strip 通过。与 PS2 的 C/C++ 源码、初始 C/C++/ASM flags 和 ThinLTO 设置一致，仍有三个打包文件不同，且缺少目标 QB 附加的 patchelf 提交，须标记为近似对照。只需下载、验摘要和提取，无构建。 |
| 本地 D G4 成品 | 保留的 Base-Dev G4 PGO-only RPM | 仅可用于拆分 PGO 与 BOLT 的贡献，已有 PGO，不满足关闭 PGO 的对照条件。 |
| 精确关 PGO 对照 | PS2 同一快照、同一输入依赖和配方，以 `--define '_without_clang_pgo 1'` 构建，保留默认 BOLT | 当前证据中未找到现成版本。需要单独安排一次获准构建，复核宏、RPM、构建环境与运行库，再与 1255391 配对。成本为一次完整打包，按已有 Base-Dev 打包约 1.5–2 小时队列外估算，资源准入和下载另计。 |
| 无 PGO、无 BOLT 的补充对照 | PS2 同一快照，另外关闭 `clang_bolt` | 用于与未优化版比较的辅助分母。需要另一次同规格构建，且和仅 BOLT 的主分母分开报告。 |

[QB 1252647](https://quickbuild.tizen.org/build/1252647) · [近似对照 RPM 和 worker 证据](../../tools/bolt/results/task227/benchmark-baseline.json) · [D G4 保留证据](196_cleanup.md)

| 时间（PST） | 执行步骤 |
| --- | --- |
| 12-22 | 确认专用安静窗口、`performance` governor、固定核心和频温采样。确认目标和对照的 RPM SHA256、源码/快照、PGO/BOLT 开关、运行库、源文件摘要和两组 argv。统一两个变体的绝对启动路径，测试编译器能启动。近似对照若先跑，结果按旧配方标注。 |
| 12-23 | 分开运行 177 TU 的多核心测量和 30 个最长 TU 的单核心测量。各变体先预热，正式 10 轮和 5 轮轮换。固定输出路径、输入和核；采集 user+sys CPU、每轮总量、环境和逐对象字节比较。检测到换页、强负载或持续热降频则保存日志，等安静窗口重做受影响轮次。 |
| 12-24 | 按 168 方法统计 TU 配对几何平均和按 TU 抽样的 95% CI，另列每轮总 CPU 中位数，报告对象一致性，保存原始表并更新资格包。精确对照未构建完成时，保留近似对照的实测和限制，结论标为待精确对照。 |

## 四、合入后正式构建复查

2026-12-11 07:42:15 PST 查询了八个工程的公开 RBS 和快照索引。Toolchain 和 Base-Dev 已出现首轮正式构建，manifest 含合入提交且任务在合入之后启动。两组均非 225 中排除的合入前 QB。 [全量索引和带行号的 worker 门禁原文](../../tools/bolt/results/task227/official-builds.json) · [审计汇总](../../tools/bolt/results/task227/official-summary.json)

| 工程及首轮构建 | x86_64 / aarch64 / armv7l | x86_64 所选 profile、版本 | 两次 Ninja 门禁（300 s 预算，均 0 违规） | BOLT R / S/N | 运行时审计与 strip |
| --- | --- | --- | --- | --- | --- |
| Toolchain `20261211.091714` | 通过 / 通过 / 通过 | T，22.1.8 校验通过 | 54.155 s / 79.805 s | 0.010176% / 0.005088% | 405 个文件、5,828 个归档成员，均通过 |
| Base-Dev `20261211.091752` | 通过 / 通过 / 通过 | D，22.1.8 校验通过 | 45.296 s / 43.971 s | 0.005088% / 0.000000% | 405 个文件、5,828 个归档成员，均通过 |

[T 首轮公开 RBS](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261211.091714/) · [D 首轮公开 RBS](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261211.091752/)

Tizen-Base、Tizen-Base-X、Tizen-Base-SC、Tizen-Base-ASAN、Tizen-Base-X-ASAN、Tizen-Base-Test 的公开索引还未出现合入后启动的正式构建，均登记为待构建。待 x86_64 公开 worker 日志出现后才能确认实际使用 D 及门禁结果。 [八工程索引原文来源](../../tools/bolt/results/task227/official-builds.json)

2026-12-11 08:26:33 PST 再核对公开索引，八个工程的上述状态未变。 [复查回执](../../tools/bolt/results/task227/official-index-recheck.json)
