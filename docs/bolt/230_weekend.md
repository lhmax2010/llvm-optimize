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

T-B3 从验过仓库摘要的 clang RPM 解出，ELF 摘要与 QB 的 strip 后收据相符。D G4 取自任务 196 的保留 RPM，原构建提交为 36986ea8。其 .text、.rodata 和 .eh_frame 的尺寸与 B3 的相应旧节一致，其中 .text 逐节校验的摘要为 35b1d2d799ea6d9daf8c13fbfa28ce13c22f2486305f88193ce3a41fb41f1dd5。用该历史参照拆分整文件差值，PGO 阶段相对 B0 少 14,485,120 B，B3 相对 D G4 多 95,758,464 B，B1 相对 B0 多 12,422,176 B。体积增长主要是旧布局保留。历史 G4 的配方和构建环境与 QB 1255391 有差异，无法单独量化内联的贡献。 [二进制、仓库摘要与日志收据](../../tools/bolt/results/task230/size-analysis.json) · [QB 1255392 的 llvm 日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261210.124421/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt)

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

正式轮尚未取得准入。校准复用任务 229 的 30 个 TU 和 CPU 1–7，任何不合格会阻塞等待。

目前没有足够的成对正式数据可给出整包比值。

周一计时结束后，请恢复 CPU 1–7 原来的 governor 设置。
