# GCC C++23 回移与 LLVM PGO/BOLT 影响

**建议先验证仅 from_range 的范围，暂缓 stage1 与 stage2。** 三层改动都在 libstdc++ 内。Stage2 新增 GLIBCXX_3.4.34 和六个 basic_string 导出，并且实测 C++26 模式的有序容器无法编译。公开的 stage2 LLVM 构建在 BOLT 的 %install 阶段失败。总部提供的 19,589 个有 profile 的函数、1,038 个 stale 和 32.7% stale sample 属转述，QB 内层日志尚未独立取得。

## 1. 总部方案评估

| 核对 | 判断 | 证据 |
| --- | --- | --- |
| B1 gcc/、libcpp/ 未变更 | 成立 | SSH 通告与本地深度 200 拉取核实 base 49c5060508c、S0 0d24f8c06f5、S1 b734d4ddaf2、S2 090cb030967。依次 merge-base 是 base、S0、S1；base 是后三层共同祖先。三层分别有 23、59、17 个提交和 107、75、62 个改动文件，均位于 libstdc++-v3/。 |
| B2 仅头文件且 ABI 不变 | 不成立 | 三层都未改 libstdc++-v3/src/。前两层未改 config/abi/，stage2 的 6eda59a2e16 修改 config/abi/pre/gnu.ver（S2 2531–2538 行）。R 与 S2 实测净增七个 dynsym 定义，含新版本节点和六个版本化函数，零删除。 |
| B3 stage2 手工适配 | 有条件成立 | S2 RPM 的 GNU++17/20/23，各自普通和 _GLIBCXX_DEBUG 的 6 个探针通过。C++26 模式的两个探针都失败在 stl_tree.h:2688，_Node_traits 未声明；实例化还报 _M_base_ptr 不存在。这是异构插入分支的实际构建问题。 |
| B4 测试覆盖充分 | 不成立 | base 的 packaging/gcc.spec:20–21、98–100、303–321、521–528 显示条件式测试 RPM 与外置脚本，常规打包无 %check。独立测试结果如下。 |
| B5 上游版本归属 | 有条件成立 | 按上游原始哈希对 GCC tag 做可达性核验，本地有适配的提交另列。无 trailer、无可达证据或只有分支证据的首发版本为 UNVERIFIED。 |

[分层、路径和 merge-base](../../tools/bolt/results/task246/layers.json) · [99 项提交与适配分类](../../tools/bolt/results/task246/commits.tsv) · [逐层 diffstat](../../tools/bolt/results/task246/) · [探针编译、运行与 DWARF 原始结果](../../tools/bolt/results/task246/probes.json)

**产物身份。** R 来自 20261214.053025，GCC/libstdc++ RPM 为 14.2.0-1.10，VCS 为 49c5060508c。S2 来自 20261228.051931，RPM 为 14.2.0-4.1，VCS 为 090cb030967。S0 产物标 MISSING。公开 20261227.083443 manifest 同时列出 0d24f8c 和 7cc762c，但它的 x86_64 GCC 与 libstdc++ RPM 为 7cc762c，同样使用 14.2.0-4.1。不能以 release 字符串认定二进制身份。这个公开镜像上的 LLVM 在 %build 就失败，不能替代 1262237。 [RPM manifest、VCS、版本、SHA256 和 URL](../../tools/bolt/results/task246/rpm-manifest.json)

**B2 运行结果。** R/S2 的 18 个采样类型在 C++17 与 C++23 下 sizeof、alignof、DWARF 成员和直接基类布局均一致。R→S2 与 S2→R 混合对象在 S2 上以 ASan 运行，各有 1,550 与 1,548 次 sized delete，尺寸不符均为 0。最后一组程序在 R 运行库上也成功，且没有引用 GLIBCXX_3.4.34。符号表说明使用新入口的消费者仍需对应版本的运行库。显式绑定一个新 GLIBCXX_3.4.34 函数的对照程序可由 S2 加载，R 加载器以版本缺失退出。S2 新增 char/wchar_t 的 _M_create_plus、_M_create_and_place、_S_allocate_at_least 各两个版本化定义，及版本节点符号。 [布局比较](../../tools/bolt/results/task246/layout-comparison.json) · [符号集合](../../tools/bolt/results/task246/symbol-versions.json) · [R 动态链接对照](../../tools/bolt/results/task246/mixed-old-runtime.json) · [新符号的显式版本依赖](../../tools/bolt/results/task246/explicit-version-dependency.json)

**B2 扩容。** std::vector<char> 从 0、1、2、4、8、16 变为 0、16、32、64；std::string 从 15、30、60、120 变为 15、31、63、127。计数 allocator 报 17 次 allocate_at_least、17 次释放，释放数量与实际分配数量全部一致。容量变化单列为行为差异，性能收益未测。 [探针原文](../../tools/bolt/results/task246/probes.json)

**B3 适配。** C++17 验证有序异构 lookup 和普通无序 lookup，C++20 起验证无序异构 lookup，C++23 验证异构 erase。异构 insert 的宏在此 RPM 只在 C++26 暴露。三处未限定的 _M_key_compare 是第 145、149、158 行构造初始化，其余调用都有限定。无冲突标记。C++26 失败路径来自第 2672 行保护的 _M_emplace_here 分支，第 2687–2689 行使用了当前基础节点接口中缺失的成员。 [源码 grep](../../tools/bolt/results/task246/stage2-key-compare.json) · [编译错误](../../tools/bolt/results/task246/probes.json)

**B4 独立测试。** 仅运行指定 23_containers 子目录和 20_util/allocator* 下的 dg-do run，排除 dg-error/dg-excess-errors，按测试指定的 -std 或默认 GNU++23。选中 813 项，已记录 813/813，PASS 801、MISSING 11、FAIL 1。失败分类为 same incompatibility under R (not isolated to the backport) 1。唯一未通过的 ext_ptr.cc 在 R/S2 同样因 fancy pointer 到原生节点指针不兼容而编译失败，未显示为回移新增失败。11 个 MISSING 由 C++26 指令、ia32 有效目标或 backtrace 测试依赖所限。逐条附首错与 R 对照。直接运行仅实现了部分 DejaGnu 指令，依赖实际测试驱动的结果标缺失或待核查。早期一个受限 cgroup OOM 后保留检查点，续跑限制每进程地址空间和降低并发。测试与重放已结束。 [测试 TSV](../../tools/bolt/results/task246/testsuite.tsv) · [失败项重试与核对](../../tools/bolt/results/task246/testsuite-reruns.json)

**B5 上游维护。** 各层到目标 tag 的可达性统计为 {"base-S0": {"UNVERIFIED": 12, "gcc-15.1.0": 11}, "S0-S1": {"gcc-15.1.0": 9, "gcc-16.1.0": 40, "upstream-main": 7, "UNVERIFIED": 3}, "S1-S2": {"gcc-16.1.0": 9, "upstream-main": 7, "gcc-16.2.0": 1}}。Stage2 涉及的 PR125890、PR126072 和 PR126800 的具体哈希和分支证据见逐项表。升级时按上游提交覆盖核对可删的回移，并逐项审阅本地适配。尤其要核对自建的符号版本节点和 GCC 14 旧节点实现的兼容处理。上游 GCC 15 已有 GLIBCXX_3.4.34 节点名，节点一致不能替代逐符号核对。 [上游可达性表](../../tools/bolt/results/task246/upstream-versions.tsv) · [GCC 15 发布说明](https://gcc.gnu.org/gcc-15/changes.html) · [GCC 16 发布说明](https://gcc.gnu.org/gcc-16/changes.html) · [libstdc++ ABI 文档](https://gcc.gnu.org/onlinedocs/libstdc++/manual/abi.html)

**功能与稳定性问题，按影响排序。**

1. Stage2 的两次公开 Base-Dev 构建均未产生正常 LLVM RPM。两次在 %install 的 llvm-bolt 命令失败。
2. Stage2 C++26 有序容器会因回移接口缺失无法编译。应补齐依赖并单独核验 P2363/P2077 路径。
3. Stage2 新增版本化导出。使用新入口的消费者与旧 libstdc++ 共存时需要独立检查。
4. 真正 S0 的日志和 RPM、stage1 的独立验证和三架构结果仍需取得。容量变化和性能收益单列，未计为正确性失败。

## 2. 建议方案

| 合入范围 | 建议 | LLVM 配合 |
| --- | --- | --- |
| 只合 from_range | 优先候选。核对 1262237 的产物源码、完整 LLVM 日志和 stale 余量，再补 C++23 容器及真实消费方测试。 | **需要先做 QB 确认。** 用 candidate GCC 与现有 LLVM profile 对验证 T、D；通过后可沿用。 |
| 加 stage1 | 暂缓，直到确认实际需要 flat_map、flat_set、mdspan。先补独立 feature、testsuite 和 LLVM 验证。 | **需要先做 QB 确认。** stage1 单独 profile 影响仍 UNVERIFIED。 |
| 全合 | 暂缓。先修 C++26 节点插入、核对 ABI 和消费方升级，再从稳定头文件重新验收。 | **目前 Stage2 + D 需要刷新 BOLT，或先以修正后的组合验证原 profile 可用。** 先确定候选 GCC 产物后在其环境刷新和验证，联合验证 GCC 产物、LLVM 资产和消费方。只在同一受验收的发布批次启用这套配对。T 的刷新需求以 T 工程 QB 为准。 |

## 3. BOLT 与 PGO

真实构建用 worker 安装的 Clang 而非 GCC 编译最终 clang，GCC RPM 提供 libstdc++ 头；G4 记录包含 -O3、-std=c++17、-flto=thin、-fprofile-instr-use。两次公开构建的 LLVM 源码均为 67192b4e，但 bootstrap release 不同，R 为 Clang 22.1.8-1.8，stage2 为 22.1.8-1.13。worker 日志第 112、118、132、187 行记录依赖，737–738 行记录选择。选中的 D profdata 为 0c44aff4a54b07716e1946da621c8ccb635b28f4c21cc4e88c86648bbe5fe32b，D fdata 为 30a056428480779fe05212b0a63cdc5ad1481ca876692eaa5cda90a71e6e34a0。

| 构建 | 公开 PGO hash-mismatch 日志条数 / 唯一函数名 | BOLT |
| --- | ---: | --- |
| R 20261214.053025 | 332 / 230 | 24854 行 N=19,655、S=0、U=1、Q=601、R=0.0050875%、S/N=0%、stale 阈值 5，成功。 |
| QB 1262237 | MISSING | HQ 转述通过。精确输入、stale 数和距 5% 的余量均为 UNVERIFIED。 |
| Stage2 20261228.051931 | 673 / 569 | 25325–25333 行 BOLT 命令失败。HQ 报告 N=19,589、S=1,038（S/N=5.299%，比 5% 多约 0.30 个百分点）、stale sample 32.7%；环节已验证，内层数字未独立取得。 |
| Stage2 20261228.234933 | 673 / 569 | 第二次失败在相同 %install BOLT 命令，使用同一 D 对。 |

R 的 0 stale 证明参考环境中的 BOLT profile 匹配良好。R 的 PGO 仍有函数哈希失配警告，公开两组间的差值也含 bootstrap 差异。 [公开日志 URL、行号与 SHA256](../../tools/bolt/results/task246/llvm-public-builds.json) · [PGO 逐行证据](../../tools/bolt/results/task246/public-pgo-warnings.tsv)

### 60 TU 对照与归因范围

从归档 G4 IR 的函数名、实际 argv 和 D fdata 的 LBR 源端计数做唯一源文件归属，含 ASTContext、SemaTemplateDeduction、SelectionDAGBuilder、SelectionDAGISel。覆盖全 D **分支记录权重 63.9482%**。函数名做编号与 ThinLTO 数字别名归一化，只计唯一 TU 归属；该计数与 BOLT 的样本权重不同。真正 stale 列表缺失，无法证实总部所指前五个或计算召回率。S2 与 R 的安装头变化中 63/64 项字节与 S2 源码直接相符；缺精确 S0 RPM，双端覆盖验证未成立，S1 与两个 minus 集保持 MISSING。

对照固定归档 G4 的 Clang 22.1.8-3.1 及 D profdata，重放原命令和同 LLVM 源码发行的生成头；用已发布的 TableGen 只重建两个 TU 缺失的 ARM/OpenCL 私有生成头。原 ThinLTO 路径保留，加入 -ffat-lto-objects 取得链接前原生 ELF；本地结果屏蔽重定位字段后对比，共 60 对可比较。该口径不会执行 ThinLTO 链接导入，也不执行 BOLT，出现或消失的函数单列。测试与重放已结束。

| 头文件组 | 编译成功 / 尝试 | PGO hash-mismatch 唯一函数名 | 整体 out-of-date 诊断 | 变化机器码函数（逐 TU） | 变化分支权重 |
| --- | ---: | ---: | ---: | ---: | --- |
| R | 60 / 60 | 58 | 0 | 基准 | 基准 |
| S0 | MISSING | MISSING | MISSING | MISSING | MISSING |
| S1 | MISSING | MISSING | MISSING | MISSING | MISSING |
| S2 | 60 / 60 | 70 | 0 | 687 | 31.2316%（可比较覆盖）/19.9721%（全 D 记录） |
| S2-minus-6eda59a2e16 | MISSING | MISSING | MISSING | MISSING | MISSING |
| S2-minus-P0401 | MISSING | MISSING | MISSING | MISSING | MISSING |

C5 校准 **UNVERIFIED**，因为 S0 的真实 stale 数与 S2 的逐函数真值都未得到。C6 的 stage1、6eda59a2e16、P0401 全组与 P2363/P2077 的独立贡献 **UNVERIFIED**。对照可观察头文件引起的局部机器码变化，不能把完整 BOLT 失败归因到其中一个提交。

[选取与覆盖](../../tools/bolt/results/task246/tu-selection.json) · [RPM 头文件核对](../../tools/bolt/results/task246/header-overlay.json) · [重放输入](../../tools/bolt/results/task246/replay-inputs.json) · [逐组 CSV](../../tools/bolt/results/task246/replay-groups.csv) · [逐 TU CSV](../../tools/bolt/results/task246/replay-tu.csv) · [生成头命令](../../tools/bolt/results/task246/private-generated-headers.json) · [实际 include 选择](../../tools/bolt/results/task246/replay-include-selection.json) · [重放汇总](../../tools/bolt/results/task246/replay-summary.json)

### HQ 的 BOLT 诊断

| 诊断 | 成功参考 | 对 stage2 可核实的范围 |
| --- | --- | --- |
| 1545 relocations | 公开成功日志未保留原始 relocation 诊断 | HQ 转述，原文及具体分母 UNVERIFIED |
| jump past end | 同一成功日志缺原始分支诊断 | HQ 转述，函数和性质 UNVERIFIED |
| 9 collisions | 成功日志缺原始碰撞诊断 | HQ 转述，计数和影响 UNVERIFIED |
| 598 not optimized | 通过的 R receipt Q=601 | 数量级在成功构建中也出现，单独无法解释失败 |
| 1,040 与 1,038 | 参考 S=0 | 差别来源 UNVERIFIED，需要完整 rewrite/bolt.log 和参数 |

三个 QB 的私有日志直链均返回 401。证据采用已核对的公开镜像和 RPM。临时文件只在 task246/ 内，未运行完整 LLVM 构建或 BOLT 重写，未修改产品、Gerrit、QB 或 245。 [状态](../../tools/bolt/results/task246/state.json)
