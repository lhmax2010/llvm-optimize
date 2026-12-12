# 230 · clang 体积与 Toolchain 整包构建时间

## 一、clang 体积

Base-Dev 的 clang-22 从仅 BOLT 到 PGO+BOLT 增加 **68,851,168 B（45.14%）**。.bolt.org.text 增加 80,472,318 B，重排后的 .text 和 .text.cold 合计缩小 13,463,506 B。B3 的旧代码节与保留的 D G4 .text 等长且 SHA256 相同。该 PGO 中间产物的 .text 比 B0 小 14,645,521 B。 [原代码摘要](../../tools/bolt/results/task230/original-text-identity.json) · [逐节账本](../../tools/bolt/results/task230/elf-size.tsv)

| 二进制 | ELF 字节 | SHA256 | PT_LOAD 数量 |
|---|---:|---|---:|
| Base-Dev B0 未优化 | 140,108,704 | 58de7f8a48c8bd6af8f615a603566517e7c53369efe003055e3d65019669d636 | 4 |
| Base-Dev B1 仅 BOLT | 152,530,880 | 858aedbf38e001063c1b53bc46c551951f375367c7c25ad9cc59d573bbf12a35 | 5 |
| Base-Dev D G4 仅 PGO，历史预重排参照 | 125,623,584 | beac093635587e0496a99bd042147a029549c84d49a5c0b694a2145d6c2d2642 | 4 |
| Base-Dev B3，QB 1255391 | 221,382,048 | 3c15d43df33d78ef452779497bc650d3d145da6f898e7d2ad2de22468bbf636b | 5 |
| Toolchain T-B3，QB 1255392 | 221,381,024 | 1d6756f00c95bd83bd5734e7497022ff8274a511674c9ea7e8bd50b62eb9bb27 | 5 |

T-B3 从验过仓库摘要的 clang RPM 解出，ELF 摘要与 QB 的 strip 后收据相符。D G4 取自任务 196 的保留 RPM，原构建提交为 36986ea8。其 .text、.rodata 和 .eh_frame 的尺寸与 B3 的相应旧节一致，其中 .text 逐节校验的摘要为 35b1d2d799ea6d9daf8c13fbfa28ce13c22f2486305f88193ce3a41fb41f1dd5。用该历史参照拆分整文件差值，PGO 阶段相对 B0 少 14,485,120 B，B3 相对 D G4 多 95,758,464 B，B1 相对 B0 多 12,422,176 B。Toolchain T-B3 的旧 .text 节为 80,727,182 B。QB 有该次 BOLT 输入的 SHA256 收据，本次可用的完整预重排 ELF 是 D G4。体积增长主要是旧布局保留。历史 G4 的配方和构建环境与 QB 1255391 有差异，无法单独量化内联的贡献。 [二进制、仓库摘要与日志收据](../../tools/bolt/results/task230/size-analysis.json) · [QB 1255392 的 llvm 日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261210.124421/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt)

| B1 → B3 组成 | 字节变化 |
|---|---:|
| 原代码 .bolt.org.text | +80,472,318 |
| BOLT 后 .text / .text.cold 合计 | −13,463,506 |
| 其他 .bolt.org.* | +349,672 |
| 节外字节（ELF/节头、对齐及未归属空洞） | +1,419,041 |
| 其他节合计 | +73,643 |
| **整文件** | **+68,851,168** |

.rodata 增 328,644 B，同时 .rodata.cold 减 798,332 B，.bolt.org.rodata 减 505,416 B。.eh_frame 增 592,920 B，.bolt.org.eh_frame 增 692,040 B。.gcc_except_table 仍为 72 B，旧副本另占 72 B。.data.rel.ro 减 46,960 B。两者均已剥离 .symtab 和 .strtab，.dynsym 和 .dynstr 分别仅增 72 B、48 B。NOBITS 不计入磁盘字节。两组 BOLT 条目都有第五个 LOAD。B1 的热、冷代码仍同原执行区映射在一起。B3 把 81,171,941 B 的热、冷代码放入新执行段，仅这两个节就比旧 .text 的 80,726,398 B 大 445,543 B，尚未计入对齐及其他同段内容。 [段表与节表](../../tools/bolt/results/task230/)

### RPM 体积

以下均为 repodata 中完整 RPM 的压缩字节数。ARM 行为各自仓库发布的 clang-accel-<目标架构>。同库另有 clang-accel-x86_64-<目标架构>，字节数及摘要见原始记录。Base-Dev 旧快照现已返回 404，使用保留的原始 repomd.xml 和校验通过的 primary metadata。安装时间 **未测**。 [Base-Dev QB 成果库](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261210.124334/repos/standard/packages/) · [Toolchain QB 成果库](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261210.124421/repos/standard/packages/) · [Toolchain 批次 1 快照](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/repos/standard/packages/)

| 工程 / RPM | 批次 1 | PS2 QB | 增量 |
|---|---:|---:|---:|
| Base-Dev clang x86_64 | 69,265,014 | 96,411,858 | +27,146,844 |
| Base-Dev clang-accel aarch64 | 151,129,538 | 177,922,426 | +26,792,888 |
| Base-Dev clang-accel armv7l | 151,145,338 | 177,893,154 | +26,747,816 |
| Toolchain clang x86_64 | 69,265,365 | 96,409,889 | +27,144,524 |
| Toolchain clang-accel aarch64 | 151,133,785 | 177,950,337 | +26,816,552 |
| Toolchain clang-accel armv7l | 151,140,693 | 177,951,485 | +26,810,792 |

可能的缩减方向包括调整 BOLT 的函数对齐和冷热拆分，尝试让重排结果放回原代码区。代价可能是热点布局退化和编译器变慢。另一方向是仅对冷代码用体积优化，不过这会改变编译参数与 profile 适配条件，也可能降低混合工作负载的收益。缩减前需同时重验 BOLT stale/strip 门禁、ARM 加速打包和编译时间。有无收益本次未测。

## 二、Toolchain 同源对照

源码 67192b4e。1255392 的 Profile URL 指向 tizen-base-toolchain_20261127.122133，Base URL 的 reference 在控制器日志解析到同一快照。按 x86_64 worker 的 129 个依赖冻结本地仓库，逐包 SHA256 与任务 227 的快照记录一致。首次预检缺旧 llvm 的两个 liblldb.so.22.1 自动依赖，按任务 228 的方式在本地求解配置忽略这两条。受控预检和首次实际 RPM 数据库查询均为 129/129，清单相同。 [依赖来源](../../tools/bolt/results/task230/T-bootstrap.json) · [预检差异](../../tools/bolt/results/task230/T-B0-buildroot-diff.json)

T-B0 的首条 CMake 命令与 QB 比较，只少 LLVM_PROFDATA_FILE 和 TIZEN_PGO_EXCLUDE_RUNTIMES 两项。内存档位控制并发及 ThinLTO 链接线程。T-B0 的 6,255 条编译命令均保留 -march=nehalem、-msse4.2 和 -mfpmath=sse，PGO profile-use、profile-generate 参数命中数均为零。 [CMake 对照](../../tools/bolt/results/task230/T-B0-cmake-diff.json) · [编译图检查](../../tools/bolt/results/task230/T-B0-compile-flags.json)

**T-B0 构建通过。** PGO 和 BOLT 均关闭。实际构建耗时 8256.5 s。保留 22 个 x86_64 RPM。逐包文件清单中，10 包有差异，0 包无可比的 QB 文件清单。各差异按原始路径列在证据中。 [RPM 摘要、清单与门禁](../../tools/bolt/results/task230/T-B0-rpm-audit.json) · [原始构建日志](../../tools/bolt/results/task230/T-B0-gbs.log.gz) · [清理记录](../../tools/bolt/results/task230/T-B0-cleanup.json)

12 个普通子包中，0 包有路径差异。

九个 debuginfo 子包的路径差异均为 Build ID 链接。llvm-debugsource 的路径含本地 RPM release 与 build 目录；归一化后，本地多 8 条、QB 多 28 条。 [调试路径分类](../../tools/bolt/results/task230/T-B0-debug-path-classification.json)

本地构建和 QB 均出现 rootstrap 检查器批量查询 spec 路径的报错，随后两项检查均报告 SUCCESS 并完成打包。T-B0 峰值 14.52 GiB，cgroup 未记录 OOM。

**T-B1 构建通过。** PGO 关闭，BOLT stale 和 strip 通过（R=0.008477%，S/N=0.004239%）。实际构建耗时 12064.1 s。保留 22 个 x86_64 RPM。逐包文件清单中，10 包有差异，0 包无可比的 QB 文件清单。各差异按原始路径列在证据中。 [RPM 摘要、清单与门禁](../../tools/bolt/results/task230/T-B1-rpm-audit.json) · [原始构建日志](../../tools/bolt/results/task230/T-B1-gbs.log.gz) · [清理记录](../../tools/bolt/results/task230/T-B1-cleanup.json)

12 个普通子包中，0 包有路径差异。

| 变体 | RPM | 字节 | SHA256 |
|---|---|---:|---|
| T-B0 | clang-22.1.8-1.x86_64.rpm | 65,658,689 | cef1eeeef7a76d4a1234d366ba8f23aa0754284147ed0d9e6f1cf2e1dbffe9bc |
| T-B0 | libllvm-22.1.8-1.x86_64.rpm | 23,673,001 | c2fabad0dcfdfccbce90a1e06afd7d48238065852f5b7914a2fb85a76e6515e7 |
| T-B0 | llvm-22.1.8-1.x86_64.rpm | 41,710,629 | 55a8a7dce4aee28a7e16fe049b573b2ee17be682a59a0a20c75518e54e866f42 |
| T-B1 | clang-22.1.8-1.x86_64.rpm | 69,233,769 | 5fb898c7967511f7c95fecf5d918ef70a1eed3627e70e98606dbef6634d2fe33 |
| T-B1 | libllvm-22.1.8-1.x86_64.rpm | 23,667,889 | 6d4653510a8a4026d156c621cde74692e44ffce8331b6cdad19c2970efe0df66 |
| T-B1 | llvm-22.1.8-1.x86_64.rpm | 41,716,937 | 58a603a21b03683f288da1d8bf3cfe1e544e9b88fd2f30887d0a35682e64d2e3 |

| 变体 | clang-22 字节 | ELF SHA256 |
|---|---:|---|
| T-B0 | 140,108,848 | 01a7ecb1f5002b1c151a1f87557790a22fba316c08f14fc295c18c9809fbfa66 |
| T-B1 | 152,531,696 | 8b5e9c6909c1e19defc2104ec3b5a94beb17a259a437c160e43b5095fd1dcf13 |
| T-B3 | 221,381,024 | 1d6756f00c95bd83bd5734e7497022ff8274a511674c9ea7e8bd50b62eb9bb27 |

[全部覆盖 RPM 摘要](../../tools/bolt/results/task230/compiler-overlays.json)

## 三、整包构建时间

**8 包、3 变体、72 次受控构建全部通过。** PGO+BOLT 相对未优化对照的整包 CPU 时间减少 12.2%，墙钟减少 3.5%。

相对仅 BOLT，CPU 时间再减少 1.3%，墙钟时间的 95% 区间跨过 1。

从 QB 1255392 和 20261211.091714 正式快照的成功日志中选出八包。两边的包源码 srcmd5 相同，所选配方的日志均未执行 %check。源码包通过 RPM 内部摘要验证，并锁定 SHA256。公共仓库基于 20261127.122133。 [选包证据](../../tools/bolt/results/task230/package-survey.json) · [源码与归档](../../tools/bolt/results/task230/package-sources.json)

| 软件包 | C 源文件 | C++ 源文件 | QB 日志耗时 (s) | 样本用途 |
|---|---:|---:|---:|---|
| bzip2 | 13 | 0 | 72 | small C, compression |
| libcap | 43 | 1 | 76 | small C, Linux capabilities |
| libxml2 | 87 | 0 | 67 | medium C, XML parsing |
| zstd | 147 | 14 | 134 | medium C, compression |
| curl | 637 | 1 | 385 | large C, network library and CLI |
| jsoncpp | 0 | 11 | 78 | small C++, JSON parsing |
| libffi | 246 | 2 | 83 | small C, calling convention library |
| cmake | 1,618 | 1,861 | 261 | large C++, build tool and utilities |

源文件按 SRC RPM 的源码 tar 统计，包含条件构建、测试及随包供应的文件。x86_64 实际编译的子集由包配置决定。八包的 T-B3 预检均在编译前受控退出。 [预检清单](../../tools/bolt/results/task230/package-preflight/)

T-B0 与 T-B3 的八组预检实际安装清单均只有相同的五个 LLVM 包不同。 [逐包构建根差异](../../tools/bolt/results/task230/package-preflight-comparison.json)

原始 GBS 预检和计时日志都已归档。 [GBS 日志归档](../../tools/bolt/results/task230/package-build-logs.tar.gz)

正式构建从 2026-12-12 14:02:02 PST 到 2026-12-12 14:56:33 PST，共 54 分 31 秒。72 个实际构建日志都确认了七路并发参数，CPU 1–7 在每次开始与结束时均为 performance，各构建 cgroup 的 OOM kill 为 0。 [最终核对](../../tools/bolt/results/task230/benchmark-verification.json)

**受控条件。** 校准时间 2026-12-12T13:58:46.068889-08:00，CPU 1–7。校准阈值沿用任务 229。每次重复运行 CPU 差≤3%、墙钟差≤5%，所选 P 核的两秒抽样最高忙碌比例≤10%。有 1 次尝试，最后一轮的负载为 [1.427734375, 4.8203125, 4.6025390625]。 [准入与环境](../../tools/bolt/results/task230/admission.json)

每个包每个变体完整构建三次。变体间比较采用每轮配对比值，A/B 投影为 ABBAAB，隔包反转起始顺序。主指标来自本次构建 cgroup 的 user+sys，墙钟覆盖整个 GBS 命令。每次 clean 重建，公共仓库、源码包、配置和 CPU 集合一致。Clang CPU 是本 cgroup 内定期采样得到的下界，极短进程和进程退出前的末尾增量可能漏记。

95% CI 通过对三对轮次重抽样得到。三个样本的区间分辨率有限，仅代表选中的包和当前机器。合计按每轮把已完成包时间相加，再计算配对比值。[统计原文与额外的包簇区间](../../tools/bolt/results/task230/package-statistics.json)

| 范围 | 变体 | CPU 中位数 (s) | 墙钟中位数 (s) | CPU 比值 [95% CI] | 墙钟比值 [95% CI] | 峰值内存 (GiB) | Clang CPU 下界 |
|---|---|---:|---:|---|---|---:|---:|
| bzip2 | T-B0 | 14.59 | 18.84 | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 1.68 | 4.3% |
| bzip2 | T-B1 | 14.56 | 17.84 | 0.9983 [0.9970, 1.0052] | 0.9469 [0.8248, 0.9758] | 1.50 | 3.0% |
| bzip2 | T-B3 | 15.20 | 19.76 | 1.0422 [1.0362, 1.0475] | 0.9875 [0.9483, 1.0951] | 1.72 | 2.8% |
| libcap | T-B0 | 14.20 | 19.84 | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 1.48 | 0.1% |
| libcap | T-B1 | 14.23 | 19.84 | 1.0023 [0.9995, 1.0033] | 1.0169 [0.9843, 1.0185] | 1.50 | 0.3% |
| libcap | T-B3 | 14.87 | 20.01 | 1.0469 [1.0467, 1.0472] | 1.0770 [1.0085, 1.1117] | 1.56 | 0.0% |
| libxml2 | T-B0 | 27.01 | 25.54 | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 1.61 | 26.1% |
| libxml2 | T-B1 | 25.83 | 24.97 | 0.9560 [0.9559, 0.9621] | 0.9888 [0.8689, 1.0944] | 1.61 | 23.1% |
| libxml2 | T-B3 | 26.00 | 24.66 | 0.9625 [0.9616, 0.9680] | 1.0090 [0.9457, 1.0616] | 1.67 | 21.3% |
| zstd | T-B0 | 45.88 | 26.73 | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 1.57 | 41.0% |
| zstd | T-B1 | 43.33 | 26.63 | 0.9444 [0.9414, 0.9458] | 0.9944 [0.9886, 1.1238] | 1.58 | 37.9% |
| zstd | T-B3 | 43.05 | 30.04 | 0.9376 [0.9366, 0.9399] | 1.1217 [1.0490, 1.1407] | 1.64 | 36.8% |
| curl | T-B0 | 50.67 | 43.37 | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 1.56 | 4.8% |
| curl | T-B1 | 48.68 | 42.57 | 0.9605 [0.9600, 0.9625] | 0.9664 [0.9465, 1.0010] | 1.56 | 4.4% |
| curl | T-B3 | 49.03 | 42.06 | 0.9675 [0.9645, 0.9680] | 0.9698 [0.9153, 1.0152] | 1.62 | 4.2% |
| jsoncpp | T-B0 | 18.98 | 18.96 | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 1.60 | 22.3% |
| jsoncpp | T-B1 | 18.39 | 18.76 | 0.9688 [0.9671, 0.9689] | 0.9920 [0.9763, 1.0105] | 1.61 | 19.0% |
| jsoncpp | T-B3 | 18.89 | 19.41 | 0.9952 [0.9937, 0.9996] | 1.0239 [1.0212, 1.1023] | 1.64 | 17.0% |
| libffi | T-B0 | 18.75 | 22.93 | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 1.50 | 0.9% |
| libffi | T-B1 | 18.63 | 22.97 | 0.9935 [0.9912, 1.0016] | 0.9949 [0.8698, 1.0022] | 1.51 | 0.4% |
| libffi | T-B3 | 19.21 | 25.37 | 1.0242 [1.0225, 1.0269] | 1.1072 [0.8623, 1.1940] | 1.57 | 0.2% |
| cmake | T-B0 | 906.79 | 181.98 | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 7.07 | 68.3% |
| cmake | T-B1 | 790.65 | 166.99 | 0.8724 [0.8719, 0.8731] | 0.9244 [0.8918, 0.9437] | 7.08 | 64.0% |
| cmake | T-B3 | 777.27 | 165.83 | 0.8565 [0.8547, 0.8593] | 0.9082 [0.8783, 0.9197] | 7.13 | 63.7% |
| 合计 | T-B0 | 1096.64 | 361.11 | 1.0000 [1.0000, 1.0000] | 1.0000 [1.0000, 1.0000] | 7.07 | 59.6% |
| 合计 | T-B1 | 974.29 | 340.68 | 0.8885 [0.8884, 0.8894] | 0.9599 [0.9168, 0.9706] | 7.08 | 54.8% |
| 合计 | T-B3 | 963.48 | 346.00 | 0.8780 [0.8763, 0.8801] | 0.9650 [0.9518, 0.9749] | 7.13 | 54.2% |

| 范围 | PGO+BOLT／仅 BOLT CPU 比值 [95% CI] | 墙钟比值 [95% CI] |
|---|---|---|
| bzip2 | 1.0421 [1.0379, 1.0453] | 1.1223 [1.0429, 1.1497] |
| libcap | 1.0447 [1.0435, 1.0472] | 1.0590 [0.9902, 1.1294] |
| libxml2 | 1.0061 [1.0059, 1.0069] | 1.0205 [0.9700, 1.0884] |
| zstd | 0.9937 [0.9917, 0.9960] | 1.0611 [1.0150, 1.1280] |
| curl | 1.0073 [1.0021, 1.0083] | 0.9689 [0.9670, 1.0505] |
| jsoncpp | 1.0272 [1.0255, 1.0336] | 1.0487 [1.0294, 1.0909] |
| libffi | 1.0309 [1.0253, 1.0315] | 1.1047 [0.9914, 1.2001] |
| cmake | 0.9810 [0.9802, 0.9850] | 0.9949 [0.9307, 1.0183] |
| 合计 | 0.9871 [0.9864, 0.9905] | 1.0156 [0.9942, 1.0382] |

已比较 828 个 ELF（含归档中的 ELF 对象）；有 0 项加载段或分配节差异。经记录的非 LLVM 构建根差异为 0 项，产出 RPM 缺失或新增 0 项。原始清单逐路径列出文件摘要、时间戳、Build ID 和可加载字节差异。 [逐轮正确性证据](../../tools/bolt/results/task230/correctness/)

完整 RPM 的 SHA256 有 378 对不同。已入包路径差异 0 项，文件内容摘要差异 0 项，mtime 差异 3177 项。 [RPM 文件与元数据差异](../../tools/bolt/results/task230/rpm-payload-summary.json)

RPM 头部的构建时间字段一致。文件级差异均为 mtime，文件摘要和 ELF 加载内容保持一致。

CMake 占 T-B0 样本合计 CPU 中位数约 82.7%。将包和配对轮次一起重抽样时，T-B3/T-B0 的 95% 区间为 CPU [0.8615, 1.0031]、墙钟 [0.9173, 1.0842]。这个区间体现包组合变化带来的不确定性。

合计的 CPU 时间变化为 -12.2%，T-B0 的 Clang CPU 采样下界为 59.6%。任务 168 的多线程 TU 配对比值是 0.8294。整包时间还包含构建根初始化、链接和打包，且工作负载与 TU 基准不同。用这次采样占比和 TU 比值估算，可观察到的编译工作部分贡献约 10.2% 的整包 CPU 节约。这是一项量级估算，进程采样下界和包间差异限制了精度。 [Toolchain TU 基准](168_benchmark_controlled.md)

已检查并清理本次整包计时剩余的构建目录，保留 RPM 和日志。 [清理清单](../../tools/bolt/results/task230/package-cleanup.json)

周一计时结束后，请恢复 CPU 1–7 原来的 governor 设置。
