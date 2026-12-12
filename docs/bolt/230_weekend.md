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

T-B0 在构建中。源码 67192b4e。1255392 的 Profile URL 指向 tizen-base-toolchain_20261127.122133，Base URL 的 reference 在控制器日志解析到同一快照。按 x86_64 worker 的 129 个依赖冻结本地仓库，逐包摘要与任务 227 保存的快照记录一致。首次预检遇到旧 llvm 的两个 liblldb.so.22.1 自动依赖。按任务 228 的做法，仅在本地求解配置忽略这两条，以复现 QB worker 的安装清单。第二次预检 129/129，无增减。 [依赖来源](../../tools/bolt/results/task230/T-bootstrap.json) · [预检差异](../../tools/bolt/results/task230/T-B0-buildroot-diff.json)

## 三、整包构建时间

从 QB 1255392 和 20261211.091714 正式快照的成功日志选出八包。两边的包源码 srcmd5 相同，所选配方的日志均未执行 %check。源码包通过 RPM 内部摘要验证，并记录完整 SHA256。以冻结的 20261127.122133 仓库为公共环境，正式数据待对照 RPM 与准入校准完成。 [选包证据](../../tools/bolt/results/task230/package-survey.json) · [源码与归档](../../tools/bolt/results/task230/package-sources.json)

| 软件包 | C 源文件 | C++ 源文件 | 样本用途 |
|---|---:|---:|---|
| bzip2 | 13 | 0 | 小型压缩 |
| libcap | 43 | 1 | 小型系统库 |
| libxml2 | 87 | 0 | 中型 XML 处理 |
| zstd | 147 | 14 | 中型压缩 |
| curl | 637 | 1 | 大型 C 网络库及 CLI |
| jsoncpp | 0 | 11 | 小型 C++ JSON 库 |
| libffi | 246 | 2 | 调用约定，源码按架构分布 |
| cmake | 1,618 | 1,861 | 大型 C++ 构建工具及其内带源码 |

源文件数来自发布 SRPM 包含的源码 tar 目录，包含条件构建、测试及随包供应的源文件。实际 x86_64 会编译的子集随配置变化。QB 1255392 的八包成功日志合计约 19 分钟，可作为单轮量级参考。八包的 T-B3 GBS 预检都在进入编译前受控退出，分别登记了构建根 RPM 清单。 [预检清单](../../tools/bolt/results/task230/package-preflight/)

按 229 方法复用 30 个校准 TU。两次运行的 CPU 时间差须 ≤3%，墙钟时间差须 ≤5%，测试前后所选核的两秒忙碌抽样须 ≤10%，CPU 1–7 governor 均须为 performance。校准不合格会阻塞等待，每 15 分钟复测。12 月 13 日 22:00 PST 起若仍不合格，计时会标作非受控条件。正式轮按包交错，每个变体各三次，并记录每次完整 GBS 表现与构建根 RPM 清单。

周一完成计时后，请恢复 CPU 1–7 原来的 governor 设置。
