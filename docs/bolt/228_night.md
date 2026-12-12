# 228 · T 错配归因、D 全量测量与 Base-Dev 仅 BOLT 对照

## 一、T 的 408 个错配函数

T 的错误权重不是源码改动造成的零点漂移。**253 个函数由目标架构参数差异解释**，权重 676,216,462 / 121,822,188,314 = **0.55508481%**。另有 **155 个混合匹配函数未能归因**，权重 805,721,506 / 121,822,188,314 = **0.66139142%**。它们在一些 TU 告警，在另一些 TU 确实得到 profile，不能把全函数的计数解释为所有编译实例都失去 profile。两类相加为 408 个函数和 1.21647623%。

| 已证实原因 | 函数 | Profile 计数 | 占总计数 |
| --- | ---: | ---: | ---: |
| 源码改动 | 0 | 0 | 0% |
| 单独换 bootstrap 编译器 | 0 | 0 | 0% |
| 目标参数差异 | 253 | 676,216,462 | 0.55508481% |
| 单独换 MLGO/生成资产 | 0 | 0 | 0% |
| 未解释，全部有匹配和错配实例 | 155 | 805,721,506 | 0.66139142% |

0 表示没有证实归因，不代表排除了全部可能性。每个函数的档案含 profile CFG hash、使用端告警 hash、TU、权重、是否在别的 TU 匹配，以及对照恢复的观测位置。 [408 个函数逐项归因](../../tools/bolt/results/task228/T-attribution.json)

### 源码和训练工具身份

已发布 T profdata 的 SHA256 为 `39171c4a5fcb6166ac86d6d47ad16c7890527a73e66c26f035fb910288f496aa`。G3 收据把它追溯到 G2 的 23 个训练 profraw，G2 使用 G1 恢复的插桩 clang。插桩产物 SHA256 为 `381789a9f576f9e6e7affe25ee568e303da6816ba28e64c86135d29c55ea06a7`。PS1 历史 provenance 的 `ir_source_identity` 及 G1 收据都指向 `2b9031dd9ab46e3fb142da13e64624de3896e8be`，树 `ef9c45fb4f6b01f7ac410271153ff7b08552985a`。另一个 `source_identity` 记录的 `ce627fa0` 不是此处的 G1 身份。两个版本间的 44 个变动路径含 22 个打包外文件，全在 BOLT 目录。对 G4 首次实际编译的错配 TU，直接源文件和通用 LLVM/Clang 头文件的 Git 树没有改动。不能据此排除打包造成的生成文件和配置差异。 [G1 恢复收据](../../tools/bolt/results/task133-n/G1-recovery.json) · [G2/G3 数据链](../../tools/bolt/results/task217/t-training-receipts.json) · [源码变动清单](../../tools/bolt/results/task228/T-G1-to-PS2-paths.tsv)

G1 来自 Toolchain 快照 `tizen-base-toolchain_20261030.061318`。按该快照 repodata 核验的 bootstrap 是 clang/LLVM 22.1.8-1.6，`clang-22` SHA256 `b61374430a36176176df03b8cb61d68c7617f6070d0cf91d958230553c935049`，另有必需的 libclang-cpp 和 libLLVM 动态库及各自摘要。227 测量用的是 `tizen-base-toolchain_20261127.122133` 中的 22.1.8-2.3，`clang-22` SHA256 `238f95b0f5d9c0ffb50cf99f2d2c495add9566936bed54285ad709d5b5f9a67e`。旧插桩产物本身用于读取编译命令，不拿它的 SHA 代替当年编译该产物的 bootstrap SHA。 [G1 bootstrap](../../tools/bolt/results/task228/T-G1-bootstrap.json) · [G4 编译器和图](../../tools/bolt/results/task227/T-graph.json)

从 G1 插桩 ELF 的 `.GCC.command.line` 提取了 2,343 条 Clang 命令，其中 2,332 条是 IR 插桩，`-vp-counters-per-site=1.5`。两边都用目标相同的 x86_64 Clang、`-O3` 和 ThinLTO pre-link。所核对 C++ 命令的 `NDEBUG`、`_GLIBCXX_USE_CXX11_ABI=1` 等主体宏一致。G4 多出 `-march=nehalem -msse4.2 -mfpmath=sse`，记录命令样本中没有这些选项。G4 T 还有额外 `-g2 -gdwarf-4`，G1 原有 `-g`，另外有记录选项拼写、诊断颜色及目录机械差异。G1 的模型/运行时 tar 与 PS2 分拆资产确有变化，但不可直接把其变化等同于命中某个 CFG。 [G1 命令原文](../../tools/bolt/results/task228/T-G1-command-section.txt.gz) · [MLGO 内容差异](../../tools/bolt/results/task228/T-mlgo-file-differences.json) · [G4 实际命令](../../tools/bolt/results/task227/T-plan.json.gz)

### 受控重放和阈值

19 个代表 TU 的原配方重放全部复现 227 的逐函数判定。换旧 bootstrap（包括旧的 libclang-cpp、libLLVM 和驱动配置）、只去 debug 差异、只换回旧 MLGO 资产，在该样本中各恢复 **0** 条错配观察。只去掉三个目标参数恢复 **55** 条，套用 17 个 TU 有记录的完整 G1 参数，并把插桩动作替换为 profile-use 后，也恢复 **55** 条。随后保留 PS2、当前编译器和其余参数，只移除那三个目标参数，重放了全数 278 个原错配 TU，诊断缺口为 0。原 253 个错配函数完全恢复，没有在这 278 个 TU 里引入新错配。典型例子是 `clang::Lexer::LexIdentifierContinue`（121,002,836）和 `llvm::TargetLowering::SimplifyDemandedBits`（94,762,999）。 [代表样本 A/B](../../tools/bolt/results/task228/T-ab-results.json) · [278 个 TU 的重放](../../tools/bolt/results/task228/T-target-all.json) · [归因复算](../../tools/bolt/results/task228/T-target-sensitivity.json)

最大未解释条目 `clang::Redeclarable<clang::TagDecl>::DeclLink::getPrevious` 的 profile 权重是 432,532,938。三个 TU 错配，但另 281 个 TU 通过同名查找。它与只在错配 TU 出现、改参数后恢复的情形不同。当前只证实实例分歧，尚未隔离出造成分歧的 pass 或生成配置。

**不建议把 1.65% 当统一阈值。** 1.21648% 是历史训练配置对当前 G4 的观测基线。仅调整原有 278 个错配 TU 时，保守的同名去重计数降到 0.66139%，而原本没有任何成功实例的 253 个函数已全数恢复。这个 0.66139% 不等于用对齐参数重编全部 5,332 个 TU 的新基线，因为未观察其他 TU 在改参数后的行为。应先固定冻结快照、bootstrap、生成资产和 G1/G4 目标参数，分项目实测重复发布的同配置基线，并同时报告“全部实例错配”和“存在匹配实例”的权重。若需要短期人工告警，用同配置历史基线的增量与已知热函数负例校准，不作发布门禁。

## 二、D 全量测量

使用 `67192b4e`、D raw profdata `0c44aff4a54b07716e1946da621c8ccb635b28f4c21cc4e88c86648bbe5fe32b`，以及 QB 1255391 x86_64 的首轮 G4 CMake 参数。固定 `tizen-base-dev_20261127.025007` 的 build.conf 和归档 primary，实际 worker 在固定快照之上还安装了 LLVM 22.1.8-3.1 和 patchelf 0.16.1-2.1。原快照 RPM 路由已 404。测量根使用 124 个同 NEVRA 的公开再发布件及 3 个同 NEVRA 的 LLVM 包，明确不声称与 QB 裸 RPM 逐字节相同。124 个中 30 个与原归档 primary 摘要相同，94 个不同。94 个的来源 SRPM、metadata build time 及 archive size 相同，93 个的 installed size 相同。这些元数据不能证明载荷完全相同。找不到 patchelf 的精确 release，但重新生成的 Ninja 默认图未引用 patchelf，CMake 也未因它报错，逐 TU 测量未用它。 [依赖来源与双摘要](../../tools/bolt/results/task228/D-dependencies.json) · [patchelf 编译范围验证](../../tools/bolt/results/task228/D-patchelf-compile-scope.json)

测量的 Clang 22.1.8-3.1 可读发布 profile，`clang-22` SHA256 `858aedbf38e001063c1b53bc46c551951f375367c7c25ad9cc59d573bbf12a35`。Ninja 图中的 profile-use 边为 5,357 条，默认 G4 构建只到达其中 5,332 条，和 QB 1255391、合入后正式构建的对象清单完全一致。T 与 D 输出对象集合相同，按相同输出比较，扣掉 `/bin/clang` 与 `/usr/bin/clang` 拼写及调试选项后，5,332 条有序 argv 无差异。两个发布 profile 共有的 176,633 个 PGO 函数名的索引 CFG hash 集合也完全一致，计数权重不相同。 [D 的 Ninja 和编译器证据](../../tools/bolt/results/task228/D-graph.json) · [T/D argv 对照](../../tools/bolt/results/task228/T-D-argv-comparison.json) · [T/D CFG 对照](../../tools/bolt/results/task228/T-D-indexed-cfg-comparison.json)

| 指标 | D |
| --- | ---: |
| 计划 / 实际 / 成功 TU | 5,332 / 5,332 / 5,332 |
| 失败 TU / 诊断缺口 | 0 / 0 |
| profile 名称数 | 176,633 |
| 唯一匹配函数 | 176,225 |
| 唯一错配函数 | 408 |
| 唯一 missing-function / 观察次数 | 141,133 / 188,480 |
| missing-function 对应的 profile 计数 | 0 |
| 未在构建中观察的 profile 名称 / 计数 | 0 / 0 |
| 去重分子 / 分母 | 1,482,036,626 / 121,811,759,826 |
| 全量 mismatch_weight | 1.21666137% |
| 相同函数名的混合判定数 | 155 |

准入到最后一次 worker 采样约 3,870 秒，汇总前 worker 墙钟 3,874.514 秒。所有 TU 累计墙钟 7,355.823 秒，分位数 P50 / P90 / P95 / P99 分别为 1.1222 / 2.6391 / 3.2162 / 5.3223 秒，范围 0.0138–15.4678 秒。观测 cgroup 峰值 2,643,578,880 B，磁盘最低可用 134,745,169,920 B。 [汇总](../../tools/bolt/results/task228/D-summary.json) · [逐 TU](../../tools/bolt/results/task228/D-per-tu.jsonl.gz) · [诊断](../../tools/bolt/results/task228/D-warning-excerpts.jsonl.gz) · [资源](../../tools/bolt/results/task228/D-resources.jsonl)

热点负例为 `llvm/lib/IR/Metadata.cpp`（所选 TU 的权重排名第 1），只在该文件的临时副本里改动 `_ZN4llvm23ReplaceableMetadataImpl11getIfExistsERNS_8MetadataE` 的分支。分子增加 1,047,942,532，目标预期增量 1,047,942,532，权重从 1.21666137% 到 2.07695806%。仅用于定位源码的 `-gline-tables-only` 复编已确认原判定不变，真正的改动重编仍用原 QB 参数。 [负例与原始告警](../../tools/bolt/results/task228/D-negative.json)

| 已证实原因 | T 函数 / 权重 | D 函数 / 权重 |
| --- | ---: | ---: |
| 源码 | 0 / 0.00000000% | 0 / 0.00000000% |
| 单独切换 compiler | 0 / 0.00000000% | 0 / 0.00000000% |
| 参数 | 253 / 0.55508481% | 253 / 0.55514673% |
| 生成文件 | 0 / 0.00000000% | 0 / 0.00000000% |
| 未解释 | 155 / 0.66139142% | 155 / 0.66151464% |

D 的 G1 记录是 `c2dadeb`，bootstrap 为 22.1.8-2.1。保留 RPM 中 `clang-22` SHA256 `73df92d5d73bdb72a103ca997354fc959cc586d05d6a8ffb1df2d2319b8dd48f`。D 的参数类别来自单变量重放，不把 T 的 G1 argv 当作 D 的历史命令。 [G1 bootstrap](../../tools/bolt/results/task228/D-G1-bootstrap.json) · [D 函数归因](../../tools/bolt/results/task228/D-attribution.json) · [D 代表 TU 对照](../../tools/bolt/results/task228/D-ab-results.json) · [D 原错配 TU 重放](../../tools/bolt/results/task228/D-target-all.json)

T、D 三个分类不仅数量相同，函数名集合也逐一相同。D 比 T 高 0.00018514 个百分点，差值来自计数权重。 [逐类别集合核对](../../tools/bolt/results/task228/T-D-g4-outcome-comparison.json)

生成必需文件时，混淆字符表引导工具链接了本地镜像中同 release 的 libLLVM，以避免提前全量构建。测量的 TU 命令未采用这项引导替换。 [引导链接原命令和替换](../../tools/bolt/results/task228/D-confusable-bootstrap.json)

D 全量验证后已清理本任务的临时测量构建根，保留检查点、诊断和对照用 RPM 输入。 [清理回执](../../tools/bolt/results/task228/D-cleanup.json)

## 三、Base-Dev 精确仅 BOLT 对照构建

QB worker 的安装清单记录 `patchelf-0.16.1-2.1`。控制日志在 LLVM worker 开始前记录了同一 QB 构建 patchelf 成功。检查了成果库的包、debug、source、builddata、日志索引和两个输入快照，未找到 2.1 x86_64 RPM。按授权使用本轮发布的 `patchelf-0.16.1-2.2.x86_64`。RPM VCS 与 Gerrit 364303 的合入 PS1 均为 `3839c407bf2f72fe61d999508515838160235197`，RPM 的 DISTURL source hash 也与 2.1 的构建作业一致。参考 x86_64 LLVM 记录只安装了 patchelf，未执行它。2.2 RPM SHA256 为 `05a2c43060339221e3944b14e8fe70971a5047e249b815a1a5d9a3d24ae9b9d0`。 [来源、RPM 头、合入及用法证据](../../tools/bolt/results/task228/only-bolt-patchelf-provenance.json) · [QB 的 Profile、Base、同轮覆盖证据](../../tools/bolt/results/task228/only-bolt-qb-repo-config.json)

构建根逐包对照的版本项目为 QB 128、本地 128。仅 QB 有 patchelf-0.16.1-2.1，仅本地有 patchelf-0.16.1-2.2。已授权替代后，NEVRA 清单一致。 本地将重建的 Profile 和 Base 镜像分开，QB 覆盖包优先，Base 最低。相同 NEVRA 的再发布 RPM 与历史归档的包级摘要差异在 D 一节保留。 GBS 解析旧 llvm RPM 的两条 liblldb 运行依赖，但 QB 的 128 项中没有 lldb。仅在本地构建配置中忽略这两条传递边，预检安装清单随后与 QB 一致（除 patchelf）。未改产品 spec、RPM 或门禁。 [本地求解器配置附录](../../tools/bolt/results/task228/only-bolt-buildconf-addendum.txt) [全部安装项差异](../../tools/bolt/results/task228/only-bolt-buildroot-diff.json) · [128 项输入来源和摘要](../../tools/bolt/results/task228/only-bolt-input-nevrs.json)

只构建 x86_64，冻结仓库不重复下载整套快照。参考 B1 清理的 BUILD 树为约 29.4 GB，为本次源码、编译、重链接和打包留 80 GiB，另留 40 GiB 看门狗空间，合计以 120 GiB 准入。CPUQuota 800%、Nice 10、idle I/O、swap 禁用，编译并发按内存档位选择。

已得到本地仅 BOLT RPM。GBS 工作者日志窗口约 7689 秒。PGO 关闭，BOLT stale 通过，strip 通过。记录到 BOLT R=0.10172509%，S/N=0.09749067%，fdata SHA256 `d9b132f9430dfed32e080c65b4422bd76eba4a9c2101a2b18a7f66c94133b326`。 [关 PGO、BOLT 与 strip 原文](../../tools/bolt/results/task228/only-bolt-gates.json) · [RPM 与 SHA256](../../tools/bolt/results/task228/only-bolt-rpm-sha256.json) · [逐路径差异](../../tools/bolt/results/task228/only-bolt-rpm-file-deltas.jsonl.gz)

| 包名 | QB 文件数 | 仅 BOLT 文件数 | 增 / 减 / 属性变动 |
| --- | ---: | ---: | ---: |
| clang | 389 | 389 | 0 / 0 / 24 |
| clang-devel | 1464 | 1464 | 0 / 0 / 1 |
| compiler-rt | 400 | 400 | 0 / 0 / 57 |
| libllvm | 3 | 3 | 0 / 0 / 1 |
| libomp | 3 | 3 | 0 / 0 / 3 |
| libomp-devel | 2 | 2 | 0 / 0 / 1 |
| lldb | 8 | 8 | 0 / 0 / 5 |
| lldb-devel | 617 | 617 | 0 / 0 / 3 |
| llvm | 106 | 106 | 0 / 0 / 82 |
| llvm-devel | 2517 | 2517 | 0 / 0 / 5 |
| llvm-static-devel | 225 | 225 | 0 / 0 / 225 |
| python-clang | 3 | 3 | 0 / 0 / 0 |

已比较的 RPM 文件路径清单一致。文件内容和属性变化见逐路径记录。

资源记录：MemoryMax 13,581,234,176 B，采样峰值 12,685,721,600 B，采样最低剩余磁盘 116,585,267,200 B，OOM kill 0，磁盘看门狗未触发。 [资源汇总](../../tools/bolt/results/task228/only-bolt-resource-summary.json)

已清理本任务的大型 BUILD/BUILDROOT，df 净变化 7,642,013,696 B。保留报告、日志和 RPM。 [清理回执](../../tools/bolt/results/task228/only-bolt-cleanup.json)

辅助对照已检查：PGO 关闭，BOLT 关闭，构建日志用时 7079 秒。 [辅助对照 RPM 与 SHA256](../../tools/bolt/results/task228/unoptimized-rpm-sha256.json) 实测主对照磁盘净占用峰值 21,879,824,384 B，双关闭按 56 GiB 工作预算及 40 GiB 看门狗保护准入。 [辅助对照准入](../../tools/bolt/results/task228/unoptimized-admission-decision.json) · [资源](../../tools/bolt/results/task228/unoptimized-resource-summary.json) · [清理回执](../../tools/bolt/results/task228/unoptimized-cleanup.json) · [构建原文](../../tools/bolt/results/task228/unoptimized-product.log.gz)
