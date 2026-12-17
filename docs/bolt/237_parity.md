# Tizen Clang 的 Chromium 编译速度定位

固定 40 个 Chromium TU 的单核 T3/G CPU 配对比值为 1.0701 [1.0636, 1.0763]。多核为 1.0796 [1.0737, 1.0842]。最慢的 Blink TU 中，时间差集中在前端，解析和模板实例化计时均增加。版本与训练覆盖的各自贡献仍待验证。mimalloc 在 Chromium 单核为 0.9953 [0.9920, 0.9982]（相对 T3）。mimalloc 在 Tizen 的 177 个 TU 上为 0.9923 [0.9871, 0.9974]。正式 T3 已启用 ThinLTO，E2 无新增开关可测。E1 和 E3 因共享磁盘未达到完整重建准入而未运行。应用分配器的组合点估计仍为 1.0651，尚未达到持平。

## 准备阶段预算

复用任务 235 对 `93b0402c` 的深度 1 对象包，在本任务目录展开固定源码。Git 树有 846,663 个文件，逻辑大小 21.29 GB，按每文件 4 KiB 向上取整为 23.55 GB。按 236 的 A1 x86_64 worker 安装清单，在公开仓库找到 630/630 个同 NEVR RPM，RPM 压缩大小按 repodata 合计 0.40 GB，安装量估算 1.68 GB。另预留 6 GB 给 GN 图、选定 TU 的生成工具及生成文件，2 GB 给 40 份预处理输入和日志，初始估算约 34 GB。预计 checkout 和 RPM 准备 15–45 分钟，GN 与依赖生成、预处理 1–3 小时，最长允许 6 小时。每次生成工作最多 `-j4`，内存 6 GiB。本任务目录的硬上限为 60 GB，另沿用 /home 的 40 GiB 共享余量看门狗。只展开到本任务目录。

GN 生成了 27,609 个目标，与 A1 一致。实际日志打印的 102 个 GN 参数及 system libs 的次序逐项一致。630 个 RPM 均按所选 repodata 的 SHA256 校验。QB 安装记录只提供 NEVR。40 个 C++ 对象均在 A1 的实际 Ninja 编译记录中出现。初筛依据全量 compdb，复核后改为只选 A1 实际编译的路径。初筛的 6 份预处理文件与最终语料隔离，计时只读取最终清单。旧 A1 日志只有步骤完成时间，抽样按组件和源文件大小分层，G 预热后用实际耗时核对分层范围。排除了 G 生成脚本明确用作 PGO 训练输入的 Blink layout_object.cc。 [GN 对比](../../tools/bolt/results/task237/gn-parity.json) · [RPM 清单](../../tools/bolt/results/task237/a1-rpm-receipt.json) · [选源和原始命令](../../tools/bolt/results/task237/chromium-selection.json)

40 个 TU 全部用 G 按 A1 的参数预处理，合计 336,427,537 B。Blink 8 个，V8 和 base 各 7 个，Skia、net 和 components 各 6 个。准备从 06:40 到 07:14 PST，用时约 34 分钟。记录尺寸上界峰值约 30.50 GB，主进程 cgroup 峰值 6 GiB。Ninja 仅收到这些 TU 所缺的生成目标。构建日志含 1,321 个生成动作、914 个生成工具相关的 C/C++ 编译和 8 次链接。完成后已删除临时 GN out 和全部对象，保留 2,881 个用到的生成文件、40 份 .ii、原始 argv 和 SHA256。清理后 /home 可用 48,082,608,128 B。 [输入与参数](../../tools/bolt/results/task237/chromium-inputs.json) · [生成文件摘要](../../tools/bolt/results/task237/generated-headers.json) · [完整依赖构建日志](../../tools/bolt/results/task237/generated-ninja.log.gz) · [资源采样](../../tools/bolt/results/task237/prep-resources.tsv)

## 发布二进制与构建参数

| 项目 | G | T3 |
| --- | --- | --- |
| 版本 | Clang 22.0.0git，LLVM revision `efe9a8c9`，同 revision 的 LLD 22.0.0 | Clang 22.1.8，Base-Dev `20261214.053025` 的 `1.9` |
| clang SHA256 | `b8af43dd56616b3eddc5c218833cabf4281c3ebfca63c8cb3a31ad694436dca5` | `be80264cbefde5ec14e6c765683e8a245c0ab4e5a64d241529976b251fe83857` |
| 文件大小 | 106,121,632 B | 221,382,048 B |
| LLVM/Clang 链接 | 无 libLLVM.so、libclang-cpp.so 或动态 C++ 标准库依赖 | 无 libLLVM.so 或 libclang-cpp.so 依赖，动态依赖 `libstdc++.so.6` |
| PIE 与 RELRO | PIE，GNU_RELRO 和 BIND_NOW | PIE，有 GNU_RELRO，无 BIND_NOW |
| PLT 证据 | 265 条 JUMP_SLOT，37 条 GLOB_DAT | 331 条 JUMP_SLOT，55 条 GLOB_DAT |
| 加固与断言 | 导入 `__stack_chk_fail`，未见 FORTIFY 的 `*_chk` 导入。Google 打包脚本明确禁用 LLVM 断言 | 可见 10 个 FORTIFY 的 `*_chk` 导入，未见 `__stack_chk_fail` 导入。QB 正式 CMake 为 `LLVM_ENABLE_ASSERTIONS=No` |
| CET | 未见 ELF property 声明 IBT/SHSTK。反汇编在 .text.cold 中确认 490 条 endbr64 指令，.text 中为零 | 未见 ELF property 声明 IBT/SHSTK。.text 和 .text.cold 均无确认的 endbr64 指令 |
| ThinLTO、PGO、BOLT | Linux 打包脚本启用三者，需按版本与最终载荷取证 | QB CMake、Ninja PGO 门禁与 BOLT 节均有证据 |
| 分配器 | 两个候选均导入 glibc 的 `malloc/calloc/realloc/free`，依赖列表均未见单独分配器 | 同左 |

G 的载荷报告 LLVM revision efe9a8c9，Chromium 同一树内的 cr_build_revision 写的是 llvmorg-22-init-14273-gea10026b-2。以下用实际载荷标识被测二进制，打包脚本用于核对构建路线，无法据此证明该载荷的每个编译开关。T0 和 T1 沿用 229 的 B0、B1。T0 关闭 PGO/BOLT，T1 只开 BOLT。两者使用常规 LLVM 构建优化。T3 以 Base-Dev 20261214.053025 的发布 RPM 为准。G 的 lld SHA256 为 `79eae016afd1e3771b7618c9c38b347652f7c6ec6e3d46e3114b390aa3ec8754`。ELF 重定位计数反映解析入口数量，不能据此给出 PLT 动态跳转次数。CET 以 ELF notes 和反汇编为准。两者都静态纳入 LLVM/Clang 代码，T3 保留动态 C++ 标准库。Google 的公开打包流程已采用 PGO、ThinLTO、BOLT，这些机制本身无法解释谁在 Chromium 上更快。 [ELF、loader 与 QB CMake 原文](../../tools/bolt/results/task237/compiler-forensics.json) · [CET 反汇编摘录](../../tools/bolt/results/task237/cet-decoded.json) · [被测载荷清单](../../tools/bolt/results/task237/tested-binaries.json) · [Google 打包选项](../../tools/bolt/results/task237/G-packaging-options.txt)

基线 llvm.spec 第 345–418 行固定化项目旗标。worker 最初的 optflags 带 -O2 和 -fstack-protector-strong，归一化后的 CFLAGS/CXXFLAGS 改为 -O3 且无栈保护参数，FORTIFY 保留。环境 LDFLAGS 为 -Wl,-z,relro,--as-needed -Wl,--gc-sections。spec 第 491–492 行还给共享库和可执行文件传独立的链接器参数。T3 的实际 QB 初次 CMake C/C++ flags 都含 `-march=nehalem -msse4.2 -mfpmath=sse -m64 -O3 -flto=thin`、`-Wp,-D_FORTIFY_SOURCE=2`、`-ffunction-sections -fdata-sections -fexceptions -fasynchronous-unwind-tables -fomit-frame-pointer`。CMake EXE/SHARED linker flags 都含 `-fuse-ld=lld -flto=thin -ffunction-sections -fdata-sections -Wl,--gc-sections -Wl,--build-id=sha1`。这两项不包含 `-fno-plt` 或 `-fno-semantic-interposition`。正式 worker 日志中的 CMake argv 提供构建级旗标。Base-Dev 同源 G4 的实际 C++ Ninja 命令有 -fPIC。 [同源 Base-Dev 的 SemaDecl.cpp argv](../../tools/bolt/results/task237/D-same-source-G4-semadecl-argv.json) · [T3 的完整 CMake argv](../../tools/bolt/results/task237/compiler-forensics.json) · [spec 行号](../../tools/bolt/results/task237/llvm-spec-build-flags.txt) · [worker 旗标原文](../../tools/bolt/results/task237/T3-worker-flag-transitions.txt)

Google 的训练脚本使用 Blink 的大型输入生成 PGO，并用 Clang 自己的 Sema 编译训练 BOLT。G 的原代码段约 2.00 MB，T3 约 80.73 MB。两套流程均使用 -use-old-text。原代码段大小说明布局不同。 [Google 的训练和 BOLT 源码摘录](../../tools/bolt/results/task237/G-training-and-BOLT.txt)

## 重建准入

沿用 228 的完整 Clang 打包 120 GiB 准入线（80 GiB 工作预算和 40 GiB 看门狗）。初始 /home 可用 72,993,079,296 B，空间不足以启动 E1 或 E3。E2 要求在 PGO+BOLT 上加 ThinLTO，发布 T3 已启用，原方案会复测同一配置。E4 使用用户空间解包的 mimalloc，保留原 T3 二进制与依赖，单独控制 `LD_PRELOAD`。 [228 的准入与实测构建成本](228_night.md) · [perf 权限原文](../../tools/bolt/results/task237/perf-probe.txt)

| 实验 | 本阶段的处理 | 构建代价和评审影响 |
| --- | --- | --- |
| E1 构建参数 | 等完整构建磁盘准入。先单独测试 -fno-plt，用同源 67192b4e 和同一 D profile 构建，BOLT 门禁不通过就记此候选未通过。再按数据决定是否另试链接或加固设置。G 和 T3 都是 PIE，且都未动态链接 libLLVM.so 或 libclang-cpp.so，目前没有证据支持去掉 PIE 或改成全静态。 | 需要一次 Clang 构建和重新验证包，查看动态 ABI、重定位与 BOLT 门禁。228 同机的仅 BOLT 对照一次为 7,689 s，作为量级参考。 |
| E2 ThinLTO | T3 的正式构建参数已为 ThinLTO，原计划的开关无配置差异。 | 无新构建。另行比较 LTO 配置时才有增量时间和内存数据。 |
| E3 Chromium 训练覆盖 | 等完整构建磁盘准入。保留原 D 的 23 个训练输入，另选 10–20 个 Chromium TU，排除固定 40 个输入和对应源。重训 PGO 与 BOLT 后按两套语料验证。 | 需要插桩和 PGO 构建，再走 BOLT 训练、门禁和基准。此前本机 G1-D 为 1,823 s，G4-D 为 4,474 s，合计约 1.75 小时，另加训练、BOLT 改写和两套语料测量。使用新 profile 的二进制须复查产品门禁和体积。 |
| E4 mimalloc | Chromium 单核 CPU 少约 0.47%，最大 RSS 增加约 58 MiB。Tizen 30 个长 TU 的配对 CPU 少 5.04%，177 个 TU 的配对 CPU 少 0.77%。已用加载器日志确认 T3 的 malloc/free 和 C++ operator new 绑定到测试分配器。 | 无 LLVM 包构建，也无依赖变更。若要进入产品，另行审阅依赖、ABI、RSS 和适用范围。 |

D profile 对应 365211 PS2 的 Base-Dev 基线。T3 的 worker 记录确认选择 D，原始 profdata SHA256 为 0c44aff4a54b07716e1946da621c8ccb635b28f4c21cc4e88c86648bbe5fe32b。E1、E3 的硬性前置是可用磁盘达到 128,849,018,880 B，基准结束后已清理重复展开的源码和初筛语料，保留正式 40 份 .ii、生成头和配置。/home 从 48,071,008,256 B 增至 70,217,646,080 B，仍差约 58.6 GB。原始浅克隆保留。两项目前只能提出可检验方案，无法赋予实测收益。 [D 选择和双 profile 摘要](../../tools/bolt/results/task237/T3-profile-receipt.txt) · [清理收据](../../tools/bolt/results/task237/cleanup.json) · [mimalloc 绑定原文](../../tools/bolt/results/task237/mimalloc-loader.txt) · [G1-D 耗时](187_night.md) · [G4-D 耗时](193_night.md)

下一轮优先验证 E3。先锁定原 23 个训练输入和 40 个留出 TU 的摘要，从相同 Chromium 源码另取 10–20 个训练 TU。只改变训练输入，保持构建和 BOLT 改写参数一致。先核对产品门禁，再在两套留出集复测。以当前单核点估计，T3 本身需再减少 6.55% CPU 才能持平。合用已测分配器时，组合估算仍需约 6.11%。G 的训练脚本证明存在 Chromium 定向训练，能否在同版 Tizen LLVM 上得到这个量级的收益，需要在 E3 的实际产物上直接与 G 配对。E1 单独保留为链接与代码生成开关的对照。

## 测量口径

单线程固定 P 核 1，正式 5 轮。多线程在独立 P 核上各运行一个 worker，正式 10 轮。采用相同主机、同一套工作目录和动态加载器，每轮轮换编译器顺序，每个变体预热一次。多核固定 CPU 1、2。单核每个 TU 的 RSS 上界中，最大的三个合计超过 5 GiB，为系统与驱动开销留出余量后采用两核。用 wait4 记录每个 TU 的 user+sys CPU 时间与峰值 RSS，另记录轮次墙钟。配对 CPU 比值先按同轮同 TU 计算，对每个 TU 取中位数，对全组做几何平均。95% 区间使用 10,000 次按 TU 的 bootstrap。Chromium 用 40 个固定 .ii，Tizen 用 168 的多核 177 个和单核 30 个。不同 LLVM 版本只核对编译成功。

在本机读取到 P 核 0–7 和 E 核 8–19。P 核 1–7 当前为 powersave，测试保持这一设置并逐轮记录频率和负载。比值服务于本机相同输入的比较。QB 同时受到预处理、整个 Ninja 图和 worker 差异的影响。测试服务设置 6 GiB、禁用 swap、400% CPU 上限、Nice=10 和 idle I/O，检查时的 cgroup 内存峰值约 3.58 GiB。已核对 14,320 次正式编译和 1,642 次预热编译均成功。 [资源记录](../../tools/bolt/results/task237/measurement-resources.txt) · [批次核对](../../tools/bolt/results/task237/verified-batches.json)

## 实测结果

CPU 时间为每个 TU 的 user+sys，比值方向为分子相对分母，低于 1 表示用时更少。IQR 为 Q3−Q1。最大 RSS 是单个编译进程的实测峰值。

### Chromium 40 个 TU

| 模式 | 变体 | 每轮 CPU 中位数（IQR），s | 每轮墙钟中位数（IQR），s | 最大 RSS，MiB | 配对 CPU 比值 [95% CI] |
| --- | --- | ---: | ---: | ---: | --- |
| [single](../../tools/bolt/results/task237/chromium/G-T0-T1-T3/single/summary.json) | G | 92.72 (1.25) | 92.81 (1.22) | 2933.6 | 基准 |
| [single](../../tools/bolt/results/task237/chromium/G-T0-T1-T3/single/summary.json) | T0 | 120.30 (1.10) | 120.41 (1.15) | 2975.0 | 1.3359 [1.3201, 1.3537] |
| [single](../../tools/bolt/results/task237/chromium/G-T0-T1-T3/single/summary.json) | T1 | 98.31 (1.18) | 98.40 (1.16) | 2960.7 | 1.0793 [1.0743, 1.0845] |
| [single](../../tools/bolt/results/task237/chromium/G-T0-T1-T3/single/summary.json) | T3 | 99.57 (1.07) | 99.67 (1.09) | 2960.2 | 1.0701 [1.0636, 1.0763] |
| [multi](../../tools/bolt/results/task237/chromium/G-T0-T1-T3/multi/summary.json) | G | 94.88 (1.17) | 51.79 (0.46) | 2933.6 | 基准 |
| [multi](../../tools/bolt/results/task237/chromium/G-T0-T1-T3/multi/summary.json) | T0 | 124.80 (2.06) | 67.63 (0.98) | 2975.1 | 1.3403 [1.3253, 1.3561] |
| [multi](../../tools/bolt/results/task237/chromium/G-T0-T1-T3/multi/summary.json) | T1 | 102.74 (1.81) | 55.92 (0.92) | 2960.7 | 1.0904 [1.0856, 1.0955] |
| [multi](../../tools/bolt/results/task237/chromium/G-T0-T1-T3/multi/summary.json) | T3 | 103.14 (1.12) | 56.15 (0.53) | 2960.2 | 1.0796 [1.0737, 1.0842] |

单核 T3/G 的 TU 配对比值为 1.0701 [1.0636, 1.0763]，对应 CPU 时间变化 +7.01%。各变体每轮 CPU 总量的中位数相除为 1.0739。以配对点估计达到持平还需要相对 T3 再减少 6.55% CPU。T3/T1 为 0.9909 [0.9835, 0.9978]。

多核 T3/G 的 TU 配对比值为 1.0796 [1.0737, 1.0842]，对应 CPU 时间变化 +7.96%。各变体每轮 CPU 总量的中位数相除为 1.0870。以配对点估计达到持平还需要相对 T3 再减少 7.37% CPU。T3/T1 为 0.9899 [0.9828, 0.9962]。

两种并行度都复现了 T3 慢于 G 的方向。相同预处理输入上的 CPU 差距约 7–8%，小于任务 236 中 x86_64 的 12.54% Ninja 编译累计时间差。QB 的累计步长、预处理和 worker 条件与本机 CPU 数据的口径不同。T3 相对 T1 的逐 TU 几何平均略低，整轮 CPU 总量中位数略高，按 G 的预热排序，最快 10 个 TU 的 T3/T1 约 0.963，最慢 10 个约 1.004–1.005。收益集中在小部分 CPU 工作量。

各组件、按 G 预热实测划分的耗时三档，以及按整轮总 CPU 加权的补充口径见 [组件统计](../../tools/bolt/results/task237/chromium-components.tsv)。G 预热依实际耗时排序见 [预热排序](../../tools/bolt/results/task237/chromium-g-warmup-ranking.tsv)。

### Tizen 留出集

| 模式 | 变体 | 每轮 CPU 中位数（IQR），s | 每轮墙钟中位数（IQR），s | 最大 RSS，MiB | 配对 CPU 比值 [95% CI] |
| --- | --- | ---: | ---: | ---: | --- |
| [single](../../tools/bolt/results/task237/tizen/G-T0-T1-T3/single/summary.json) | G | 58.18 (0.10) | 58.26 (0.10) | 676.8 | 基准 |
| [single](../../tools/bolt/results/task237/tizen/G-T0-T1-T3/single/summary.json) | T0 | 72.61 (0.63) | 72.70 (0.53) | 730.7 | 1.2949 [1.2665, 1.3218] |
| [single](../../tools/bolt/results/task237/tizen/G-T0-T1-T3/single/summary.json) | T1 | 62.92 (0.64) | 63.00 (0.63) | 702.0 | 1.0897 [1.0806, 1.0982] |
| [single](../../tools/bolt/results/task237/tizen/G-T0-T1-T3/single/summary.json) | T3 | 60.22 (0.40) | 60.29 (0.40) | 703.2 | 1.0431 [1.0358, 1.0498] |
| [multi](../../tools/bolt/results/task237/tizen/G-T0-T1-T3/multi/summary.json) | G | 70.26 (0.37) | 38.23 (0.16) | 676.8 | 基准 |
| [multi](../../tools/bolt/results/task237/tizen/G-T0-T1-T3/multi/summary.json) | T0 | 88.09 (0.36) | 48.03 (0.20) | 730.7 | 1.3053 [1.2937, 1.3167] |
| [multi](../../tools/bolt/results/task237/tizen/G-T0-T1-T3/multi/summary.json) | T1 | 75.32 (0.05) | 41.05 (0.05) | 702.0 | 1.0993 [1.0958, 1.1028] |
| [multi](../../tools/bolt/results/task237/tizen/G-T0-T1-T3/multi/summary.json) | T3 | 72.37 (0.10) | 39.37 (0.08) | 703.2 | 1.0707 [1.0649, 1.0768] |

单核使用任务 168 确定的 30 个最长 TU，多核使用同一套 177 个留出 TU。此处使用同一组本机编译器与核集合。

Tizen 单核 T3/T1 为 0.9547 [0.9501, 0.9593]。

Tizen 双核 T3/T1 为 0.9743 [0.9707, 0.9780]。

### 编译阶段

对 G 单核记录中最慢的 blink-07，同核执行每个编译器 3 次 -ftime-trace。时长是跟踪事件的墙钟中位数。解析、模板实例化、优化等嵌套事件可重叠。编译边生成 ThinLTO bitcode。链接阶段未计入。 [完整阶段统计](../../tools/bolt/results/task237/chromium-time-trace.json) · [原始跟踪](../../tools/bolt/results/task237/chromium-traces.tar.gz) · [Clang 22 跟踪选项](https://releases.llvm.org/22.1.0/tools/clang/docs/ClangCommandLineReference.html#cmdoption-clang-ftime-trace)

| 跟踪项 | G，s | T3，s | 差值，s |
| --- | ---: | ---: | ---: |
| ExecuteCompiler | 16.545 | 18.842 | +2.297 |
| Frontend | 15.644 | 17.937 | +2.293 |
| Backend | 0.799 | 0.810 | +0.010 |
| Optimizer | 0.790 | 0.803 | +0.013 |
| ParseClass | 8.529 | 9.754 | +1.225 |
| InstantiateClass | 5.506 | 6.317 | +0.811 |
| InstantiateFunction | 6.961 | 8.196 | +1.235 |

这个大型 Blink TU 的编译器总时间多 2.297 s，其中前端多 2.293 s，后端差 +0.010 s。下一步优先验证 Chromium 训练覆盖。这个跟踪来自单个 TU，能定位时间落在哪个阶段。不同 LLVM revision、训练和构建参数的各自贡献仍待实验区分。

perf 采样与计数均受限。跟踪支持区分 Clang 的编译阶段，malloc/free 与 PLT 开销没有独立的周期归因。

### E4 分配器 A/B

| 模式 | 变体 | 每轮 CPU 中位数（IQR），s | 每轮墙钟中位数（IQR），s | 最大 RSS，MiB | 配对 CPU 比值 [95% CI] |
| --- | --- | ---: | ---: | ---: | --- |
| [single](../../tools/bolt/results/task237/chromium/T3-T3M/single/summary.json) | T3 | 98.40 (0.11) | 98.50 (0.12) | 2960.3 | 基准 |
| [single](../../tools/bolt/results/task237/chromium/T3-T3M/single/summary.json) | T3 + mimalloc | 97.94 (0.07) | 98.03 (0.07) | 3018.1 | 0.9953 [0.9920, 0.9982] |

给 T3 加载 mimalloc 时只设置 LD_PRELOAD，配对 CPU 比值为 0.9953 [0.9920, 0.9982]，对应变化 -0.47%。不需要重建 LLVM 包。

最大 RSS 从 2960.3 MiB 增加至 3018.1 MiB。G 和 T3 基线都依赖 glibc 分配符号，这项试验量化替换 T3 分配器的收益。

| 模式 | 变体 | 每轮 CPU 中位数（IQR），s | 每轮墙钟中位数（IQR），s | 最大 RSS，MiB | 配对 CPU 比值 [95% CI] |
| --- | --- | ---: | ---: | ---: | --- |
| [single](../../tools/bolt/results/task237/tizen/T3-T3M/single/summary.json) | T3 | 59.50 (0.02) | 59.57 (0.01) | 703.2 | 基准 |
| [single](../../tools/bolt/results/task237/tizen/T3-T3M/single/summary.json) | T3 + mimalloc | 54.62 (0.06) | 54.70 (0.06) | 706.0 | 0.9496 [0.9376, 0.9608] |
| [multi](../../tools/bolt/results/task237/tizen/T3-T3M/multi/summary.json) | T3 | 72.34 (0.04) | 39.34 (0.07) | 703.2 | 基准 |
| [multi](../../tools/bolt/results/task237/tizen/T3-T3M/multi/summary.json) | T3 + mimalloc | 67.30 (0.08) | 36.45 (0.05) | 706.0 | 0.9923 [0.9871, 0.9974] |

Tizen 两个口径的 CPU 总量中位数分别下降 8.19% 和 6.96%。把双核结果也只取单核所用的同一批 30 个长 TU，配对比值为 0.9506。177 个 TU 平权后的结果更接近 1，说明收益更多落在较长的编译。

用两项独立配对测量的点估计，T3 + mimalloc 对 G 约为 1.0651。这两项测试分开进行，组合值是估算。按此估算，距离持平还需 6.11% 的 CPU 降幅。

已结束计时步骤累计 186.5 分钟。 [各步骤退出状态和耗时](../../tools/bolt/results/task237/benchmark-stages.jsonl)
