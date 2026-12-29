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

从归档 G4 IR 的函数名、实际 argv 和 D fdata 的 LBR 源端计数做唯一源文件归属，含 ASTContext、SemaTemplateDeduction、SelectionDAGBuilder、SelectionDAGISel。覆盖全 D **分支记录权重 63.9482%**。函数名做编号与 ThinLTO 数字别名归一化，只计唯一 TU 归属；该计数与 BOLT 的样本权重不同。真正 stale 列表缺失，无法证实总部所指前五个或计算召回率。246b 补查后，S2 与 R 的全部 64 项安装头变化均与 S2 源码逐字节相符。精确 S0 RPM 仍缺失，双端覆盖验证未成立，S1 与三个 minus 集保持 MISSING。

对照固定归档 G4 的 Clang 22.1.8-3.1 及 D profdata，重放原命令和同 LLVM 源码发行的生成头；用已发布的 TableGen 只重建两个 TU 缺失的 ARM/OpenCL 私有生成头。原 ThinLTO 路径保留，加入 -ffat-lto-objects 取得链接前原生 ELF；本地结果屏蔽重定位字段后对比，共 60 对可比较。该口径不会执行 ThinLTO 链接导入，也不执行 BOLT，出现或消失的函数单列。测试与重放已结束。

| 头文件组 | 编译成功 / 尝试 | PGO hash-mismatch 唯一函数名 | 整体 out-of-date 诊断 | 变化机器码函数（逐 TU） | 变化分支权重 |
| --- | ---: | ---: | ---: | ---: | --- |
| R | 60 / 60 | 58 | 0 | 基准 | 基准 |
| S0 | MISSING | MISSING | MISSING | MISSING | MISSING |
| S1 | MISSING | MISSING | MISSING | MISSING | MISSING |
| S2 | 60 / 60 | 70 | 0 | 687 | 31.2316%（可比较覆盖）/19.9721%（全 D 记录） |
| S2-minus-6eda59a2e16 | MISSING | MISSING | MISSING | MISSING | MISSING |
| S2-minus-P0401 | MISSING | MISSING | MISSING | MISSING | MISSING |
| S2-minus-P2363/P2077 | MISSING | MISSING | MISSING | MISSING | MISSING |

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

## 246b 补充

**S2 的安装头已完整复现。精确 S0 的 RPM 和 LLVM worker 日志仍缺失，因此五个补充对照组没有重放，不能给各提交组分配错配权重。** 同时确认 S2 占用了上游已有的 `GLIBCXX_3.4.34` 节点名，其六个符号的版本绑定与上游不同。

### 1. S0 与混合镜像的身份

| 入口 | GCC 身份及结果 |
| --- | --- |
| QB 1261223 对应的 `20261217.062312` | 总部提供 `036bf44b878`。RBS 和 snapshots 的目录、标准 manifest 和 RPM repodata 均返回 HTTP 404。 |
| QB 1262237 对应的 `20261218.084210` | 预期 `0d24f8c06f5fdd7a6b87b832dc3afacf07328fb4`。两个公开入口的同类请求均返回 HTTP 404。GCC 远端通告该提交是 `sandbox/dkson95/cxx23-from_range` 的分支头。 |
| 12 月 16–26 日的 RBS 与 snapshots 公开索引 | 两个索引各只有 `20261223.122354`。两个 manifest 都只有 GCC `49c5060508ce8a6ed6beca375233688a6bdd9140`。 |
| RBS `20261227.083443` | manifest 同时列出 `0d24f8c06f5` 和 `7cc762cb0279`。该镜像的 x86_64 GCC 和 libstdc++ RPM 均指向 `7cc762cb0279e1325c8cc56ea15809301ae1eef3`。 |

两个 QB 的页面请求重定向到登录页，下载入口返回 HTTP 401。S0 的包 VCS、N/M/S/U/Q、R、S/N、选中的 profile 对与摘要、PGO hash-mismatch 总行数及去重函数数、bootstrap clang NVR 和距 5% 的余量均为 **MISSING**。拿到该次 worker 日志后，分别以 `5% − R` 和 `5% − S/N` 计算百分点余量。现有混合镜像在 Clang 构建时先遇到 `stl_tree.h:1478:14: error: unknown type name '_Node_ptr'; did you mean '_Base_ptr'?`，无法从该镜像取得 S0 stale 数据。 [公开入口探测](../../tools/bolt/results/task246/b-snapshot-http.tsv) · [manifest、RPM VCS 与指标缺口](../../tools/bolt/results/task246/b-s0-evidence.json) · [RBS 索引](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/)

`7cc762cb0279` 的分支和它与 `090cb030967` 的 Git 祖先关系为 **UNVERIFIED**。远端通告无匹配 ref，按完整 SHA 读取被拒，只读变更查询无记录。产物层面可确定，7cc 和 S2 的 828 个安装头有 827 个逐字节相同，唯一差异是 `bits/stl_tree.h`；7cc 缺少 S2 的 `_Node_ptr` 等适配，且 `_M_equal_range_tr` 实现不同。7cc 的该文件摘要也不匹配 S1→S2 已核对的任何提交。同样的六个 `basic_string` 符号在两份 RPM 中均导出为 `GLIBCXX_3.4.34`。 [头文件来源遍历](../../tools/bolt/results/task246/b-mirror-header-lineage.tsv) · [镜像头文件 diff](../../tools/bolt/results/task246/b-mirror-stl-tree.diff) · [RPM 动态导出](../../tools/bolt/results/task246/symbol-versions.json)

### 2. 安装头覆盖

以 R 的 825 个安装头为底，覆盖 S2 源码对应的 64 个变动路径，其中 3 个是新增项。覆盖后的 828 个文件与 S2 RPM 全量 SHA256 逐路径相同，无 configure 生成文件例外。上一轮唯一未匹配项 `x86_64-tizen-linux-gnu/bits/stdc++.h` 是 PCH 的安装锚点，`libstdc++-v3/include/Makefile.am:1083–1086` 把它指向 `include/precompiled/stdc++.h`。之前的映射遗漏了 `precompiled/`。补上规则后，R 和 S2 的锚点均与各自 Git 源文件逐字节相同。精确 S0 RPM 尚未取得，双端验证仍为 **MISSING**。 [全量覆盖校验与源路径映射](../../tools/bolt/results/task246/b-header-overlay.json)

### 3. 60 TU 重放与校准

S0、S1、S2-minus-6eda59a2e16、S2-minus-P0401（`e14352eff18` 至 `5c88bbf9097` 共九个提交）及 S2-minus-P2363/P2077（`684d4ab8c57` 至 `090cb030967`）均为 **MISSING**。按双端覆盖门禁，未创建 revert 集合或启动这些组的重放。既有两组各编译 60/60 个 TU，R 和 S2 的 PGO hash mismatches 去重后分别为 58 和 70。S2 对 R 的 687 个变化函数占已评分分支记录权重 31.2316%，占全 D fdata 分支记录权重 19.9721%。总部的 32.7% 是完整 BOLT stale sample 比例，分母与这两项不同。S0 和 S2 的校准均 **UNVERIFIED**，三段改动的独立贡献率也 **UNVERIFIED**。 [分组重放 CSV](../../tools/bolt/results/task246/replay-groups.csv) · [统计口径与重放范围](../../tools/bolt/results/task246/replay-summary.json)

### 4. ABI 版本节点

`6eda59a2e16` 指向上游 `acfdad706d8acca6c4ed6ef3b63c2e02f1c47881`。两处补丁添加相同导出模式，上游原提交在 `gnu.ver:2632–2633` 将模式放在 `GLIBCXX_3.4.36`，Tizen S2 在 `gnu.ver:2531–2538` 为它们新建 `GLIBCXX_3.4.34`。上游当前 master 固定为 `47ed7821b813d0b1e0bf876bcc62d607c5519bf2`，模式归在 `GLIBCXX_3.4.37`。 [Tizen diff](../../tools/bolt/results/task246/b-abi-tizen.patch) · [上游原始 diff](../../tools/bolt/results/task246/b-abi-upstream.patch) · [逐 ref 导出规则和版本节点](../../tools/bolt/results/task246/b-abi-gnu-ver.txt)

| GCC Git ref | `_M_create_plus` | `_M_create_and_place` | `_S_allocate_at_least` |
| --- | --- | --- | --- |
| 15.1.0、16.1.0、16.2.0 | 无定义和导出 | 无定义和导出 | 无定义和导出 |
| 上游原提交 `acfdad706d8` | `GLIBCXX_3.4.36` | `GLIBCXX_3.4.36` | `GLIBCXX_3.4.36` |
| 上游 master `47ed7821b81` | `GLIBCXX_3.4.37` | `GLIBCXX_3.4.37` | `GLIBCXX_3.4.37` |
| Tizen S2 x86_64 RPM | `GLIBCXX_3.4.34` | `GLIBCXX_3.4.34` | `GLIBCXX_3.4.34` |

旧版 `GLIBCXX_3.4.21` 的广义模式也能匹配 `_M_create_and_place` 的拼写。三个上游发布 tag 的 `basic_string` 源码没有它的定义，因此不会由该模式导出它。S2 的 x86_64 ELF 已确认 char 和 wchar_t 两组共六个实际绑定都在 `.34`。 [上游定义核对](../../tools/bolt/results/task246/b-abi-definitions.txt) · [六个名字的模式匹配明细](../../tools/bolt/results/task246/b-abi-symbols.tsv)

- **版本节点内容冲突：成立。** GCC 15.1 的同名节点包含 `__format` 转码、`__sso_string` 和 `basic_string::_M_construct<bool>`。S2 将另三类函数放入该节点。两个发行系复用了同一个节点标签，契约不同。
- **依赖这六个 `@GLIBCXX_3.4.34` 导出的二进制能迁移到原样上游 GCC 15/16：不成立。** 三个发布 tag 缺少所需符号本身。即使未来上游提供的是同名的 `.37` 符号，现有二进制仍要求 `.34`。原来的实际 S2 ELF 引用夹具在 S2 加载成功，在 R 因缺少节点失败。本轮补充夹具保留 `.34` 节点、仅把引用符号放到 `.37`，加载器仍明确拒绝该符号。升级需保留经验证的旧版本兼容实现，或重建依赖方。 [实际 S2/R 加载夹具](../../tools/bolt/results/task246/explicit-version-dependency.json) · [同名不同版本的加载夹具](../../tools/bolt/results/task246/b-abi-loader.json) · [GNU ld 符号版本规则](https://sourceware.org/binutils/docs/ld/VERSION.html)

### 5. 4,096 B 的堆分配微测

使用 R 和 S2 各自 RPM 的编译器、头文件和运行库，在隔离根中逐个 `push_back`，`vector<int>` 插入 1,024 项，另外两种插入 4,096 项。逐次记录 `operator new` 请求和 `malloc_usable_size`。glibc 2.40 的测试关闭 mmap 分配，x86_64 普通 chunk 大小为 usable + 8 B。下表最终值只计容器仍持有的堆 chunk，峰值只计容器同时持有的 usable 字节。 [glibc 2.40 的块大小公式](https://raw.githubusercontent.com/bminor/glibc/glibc-2.40/malloc/malloc.c#L1301-L1306)

| C++23 容器 | R → S2 分配次数 | R → S2 请求总量（B） | R → S2 峰值 usable（B） | R → S2 最终 chunk（B） |
| --- | ---: | ---: | ---: | ---: |
| `vector<char>` | 13 → 9 | 8,191 → 8,176 | 6,160 → 6,160 | 4,112 → 4,112 |
| `vector<int>` | 11 → 9 | 8,188 → 8,176 | 6,160 → 6,160 | 4,112 → 4,112 |
| `string` | 9 → 9 | 15,339 → 16,352 | 11,536 → 12,304 | 7,696 → 8,208 |

本测试的 C++23 `string` 最终多占 512 B（6.65%），峰值 usable 多 768 B。两种 vector 的最终堆占用不变，并减少分配次数。C++17 下三种容器的完整分配序列均与 R 相同。结果限于此工作负载和分配器。 [探针源码](../../tools/bolt/results/task246/b-memory.cpp) · [逐次分配事件](../../tools/bolt/results/task246/b-memory-events.csv) · [完整汇总](../../tools/bolt/results/task246/b-memory-summary.csv) · [运行与加载器收据](../../tools/bolt/results/task246/b-memory-run.json)

### 6. 仅继续 G4–G8 的维护入口

**支持同一次刷新断点续跑。** 保留同一项目、生成快照、配置和 G1–G3 收据及产物，且 G4 尚未完成时，`generate` 会跳过校验通过的 G1–G3。配置发生变化会拒绝续跑，收据里的每个产物均核对 SHA256 和大小。若已有完整 G4–G8 检查点，同一命令也会跳过已完成的阶段。

```bash
python3 tools/skills/tizen-llvm-offline-profile/scripts/refresh.py \
  --config "$REFRESH_CONFIG" generate --project D --show-wait
```

底层 `pgo_pair.py --resume --stages pgo-build,bolt-tools-relink,bolt-instrument-train-merge,bolt-match,write-manifest` 同样要求前置收据与当前输入身份匹配。源码树、配方、快照、构建配置变化会使旧收据失效。目前没有从发布 manifest 安全导入独立旧 PGO 数据、跨构建环境直接起跑 G4 的入口。需增加绑定项目、LLVM 版本与 profdata 摘要的导入及交接收据，保留 G4–G8 的现有门禁，随后才能把这个路径纳入维护流程。 [refresh 编排脚本](../../tools/skills/tizen-llvm-offline-profile/scripts/refresh.py) · [底层阶段驱动及检查点](../../tools/skills/tizen-llvm-offline-profile/scripts/pgo_pair.py)

[英文回复草稿](246_hq_reply_draft.md) 已按要求分为三部分，供审阅。

## 246d：from_range 层独立验证

**S0 在 x86_64 的导出符号未变，两个架构的样本布局一致，但当前提交不应合入。** 验证重现了多键哈希容器的已有 API 回归、C++98 填充算法编译回归、C++23 deque 范围插入和 map 类模板实参推导缺陷，以及公共头文件泄漏的诊断状态。246c 的 QB 日志确认 S0 在 x86_64 LLVM 构建通过 BOLT 门禁，R 为 2.6705%，S/N 为 2.5218%。本节的功能结论来自独立复验。

### 1. 头文件和导出符号

以 R 的 RPM 头文件为底，从 S0 的 `0d24f8c06f5` 覆盖 44 个已安装的变动头。覆盖前，44 个 R 文件逐字节匹配 base 的对应源码。覆盖后得到同样的 825 个安装路径，未安装的 `bits/version.def` 保留在 Git 源码侧。标记为 **SYNTHETIC**，精确 S0 RPM 的逐文件核对为 **UNVERIFIED**。 [路径映射、编译器和运行库摘要](../../tools/bolt/results/task246/d-synthetic-s0.json)

使用 R 的 Tizen GCC 14.2.0 和同一份 S0 `src/`，分别配 R、S0、S2 头编译。`base..S2` 的 `src/` 文件一致。每组 52/52 个对象编译成功，包括 30 个 `*-inst.cc` 和 22 个直接包含变更头的编译单元。编译参数来自参考 GCC worker 的各 TU 命令，保留语言模式、模板实例化、PIC 与目标参数。将构建目录路径映射到隔离根，按打包规则重建未安装的 `largefile-config.h`、`compatibility.h` 和 `tzdata.zi.h`。 [逐 TU 参数和结果](../../tools/bolt/results/task246/d-symbol-compile.tsv) · [生成头依据](../../tools/bolt/results/task246/d-generated-headers.json)

S0 较 R 的对象层全局可见定义增加 11 个、减少 4 个。用 R 的 GNU ld 和原版 `gnu.ver` 对对象符号清单实际求值，覆盖旧节点的宽泛匹配和 `extern "C++"`。S0 导出增加 **0**、删除 **0**。S2 校准精确复现 RPM 中的 **六个新增函数和一个 `GLIBCXX_3.4.34` 节点符号**，无删除。结论为 **from_range 层不改变导出符号：已验证**，范围限于这次 R 编译器和 SYNTHETIC S0 头文件对照。 [对象差分、实际导出清单及 RPM 校准](../../tools/bolt/results/task246/d-symbols.json)

### 2. 功能及回归

- **布局与混合链接通过。** x86_64 上，C++17 和 C++23 各 18 个被测类型的大小、对齐和 DWARF 成员布局均一致。R↔S0 两个方向分别编译调用方和被调用方，链接 R 运行库后，ASan 与 sized delete 夹具均通过。 [布局和混合链接收据](../../tools/bolt/results/task246/d-probes.json)
- **语言模式与 debug 探针。** C++17/20 的普通与 debug 探针通过，未暴露 from_range 功能宏。C++23 和 `gnu++2c` 在普通与 debug 模式均复现 `deque::insert_range` 的重载错误。隔离该调用后，其余被测容器的范围构造、追加和插入均通过。11 个公共头的 132 项独立编译核对中，通过 126 项，其余 6 项是 R 和 S0 对相同的三个 C++11 才有的头拒绝 C++98。 [范围探针](../../tools/bolt/results/task246/d-from-range.cpp) · [头文件与模式矩阵](../../tools/bolt/results/task246/d-header-modes.tsv)
- **同一 813 项 testsuite。** 782 项通过，其中 239 项按测试原意拒绝非法操作。26 项失败，21 项在 R 上同样失败，其中 fancy pointer 用例只移动了报错行。其余 5 项是 S0 新 API 的缺陷，分别为 deque 的范围插入与四种 map 的 from_range 推导。R 没有这些范围 API，独立小用例和 S2 的 GNU++23 复验确认了失败性质。5 项缺有效目标，分别为 4 个 ia32 项和 1 个 stacktrace 项。 [813 项逐个分类及对照诊断](../../tools/bolt/results/task246/d-testsuite.tsv)

| 独立复现 | 结果与最小修复方向 |
| --- | --- |
| `unordered_multiset` 和 `unordered_multimap` 使用同一个哈希桶，以 `1,2,1` 赋值 | `036bf44b878` 因 `_M_insert_range` 缺失而无法编译。最终 S0 能编译，但 C++11/17/23 的 `count(1)` 和 `equal_range(1)` 都只看到 1 项，R 均看到 2 项。`0d24f8c06f5` 复制的上游赋值体也对多键容器调用了 `_M_insert_unique_node`。多键分支应使用保留等价键连续性的插入路径。 |
| `deque<int>::insert_range` 接收数组或 `views::istream` | 数组路径的 `difference_type` 参数使变参单元素 `_M_insert_aux` 胜出。input-only 路径的 `_M_emplace_aux` 在 S0 无定义。补齐已在 S2 中出现的 `b2ca4405f`；S2 的两个 GNU++23 用例均通过。 |
| map、multimap、unordered_map、unordered_multimap 从 `pair<const long, const float>` 推导 | `ranges_base.h:1097–1098` 保留 mapped type 的 `const`，预期是 `float`。S2 的 GNU++23 用例通过，S2 的 `gnu++2c` 仍受已记录的 S2 `_Node_traits` 错误影响。应一起核对 `d7840c8f7` 的 cv/ref 去除和 `f45f937bc` 的 tuple 支持。 |
| C++98 下以自定义 forward iterator 调用 `std::uninitialized_fill` | R 通过，S0/S2 试图对 `char` 使用一元 `*`。`stl_uninitialized.h:354` 的 fallback 调用了 copy helper，应调用 fill helper。相同探针在 C++11/17 均通过。 |
| `<ranges>` 后使用 `__int128` 并启用 `-Werror=pedantic` | R 在 C++20/23/26 拒绝，S0 全部接受。`ranges_base.h:46–47` 的诊断状态没有 `pop`，应删除这个额外 pragma 块或将其限制在库内。 |

[哈希、deque 和 CTAD 小用例收据](../../tools/bolt/results/task246/d-focused-regressions.json) · [C++98 填充收据](../../tools/bolt/results/task246/d-uninitialized-fill.json) · [诊断状态复现](../../tools/bolt/results/task246/d-header-diagnostics.json)

### 3. 23 个提交审查

逐文件对比 Tizen 与上游的增删行，忽略 hunk 行号和未改上下文。**13 个 IDENTICAL、4 个 DIFFERENT-OK、6 个 ISSUE**。ISSUE 包括上游缺陷随回移进入 S0 的情况，以及 `5478a833f78` 的阶段性编译故障。`0d24f8c06f5` 修复了该编译故障，但引入了上述多键语义回归。 [每个提交的结论和影响](../../tools/bolt/results/task246/d-review-verdicts.tsv) · [全部有差异的文件与行级差分](../../tools/bolt/results/task246/d-review-hunk-deltas.txt)

- `fa71963e034` 实际只加入 `__not_allocator_like`，与提交说明指定的 `92381894b36` 中 `alloc_traits.h` hunk 一致。条件仍是 GCC 14.2 的 `__cpp_concepts >= 201907L`。关联用法保留在 C++23 范围构造或推导重载中。
- `036bf44b878` 的本体对应最后一个相关 trailer `ae54d8cb51eb5cc1f5a3d319cc1840d2e9bfcbfc`。`__glibcxx_ranges_to_container` 在 S0 中保留作 `from_range_t` 的定义条件，公共容器的范围操作使用 `__glibcxx_containers_ranges`。额外的请求宏和头文件列在逐行差分中。新增的 `_GLIBCXX26_RANGE_ALGO_DEF_VAL_T` 在 S0 没有使用点。 [上游 r15-9380](https://gcc.gnu.org/pipermail/libstdc%2B%2B-cvs/2025q2/042917.html)
- `0d24f8c06f5` 只导入 `_Hashtable::operator=(initializer_list)` 的函数体，`_M_insert_range` 的被移除调用已清除。S0 中仍存在的 `_M_insert_range_multi` 有定义和调用，故障在新赋值循环错误选择 unique 插入路径，与 C++23 宏无关。

### 4. armv7l 布局

**通过。** 使用参考快照的 `gcc`、`gcc-c++` 和 `libstdc++-devel` 14.2.0-1.8 armv7l RPM，在现成的 `qemu-arm-static` 下用 RPM 自带编译器和汇编器生成对象。C++17 和 C++23 每种模式的 18 个布局在 R 与 SYNTHETIC S0 间一致。此项只编译及比较 DWARF，ARM 运行和链接为 **UNVERIFIED**。 [RPM 摘要、命令和 ARM 布局](../../tools/bolt/results/task246/d-armv7l.json)

执行中有一次冒烟探针与两组编译任务重叠启动，随即中止该探针，待一组结束后在并行限额内重跑。上述结论使用重跑收据。

## 246e：sandbox 与 stage1 的修复和审查

**E4 全部通过。** 系列 1 含 5 个修复，系列 2 含 59 个重放提交。两套均已从实际补丁干净应用并验证。 [S0 封面](../../tools/bolt/results/task246/e-patches/s0/0000-cover-letter.patch) · [S1 封面](../../tools/bolt/results/task246/e-patches/s1/0000-cover-letter.patch) · [补丁 SHA256](../../tools/bolt/results/task246/e-patch-sha256.json)

### A. 上游与真实 RPM

用 S2 的真实 x86_64 RPM 编译并运行多键赋值夹具。C++11、C++17 和 C++23 都保留 3 个节点，但多键容器的 count(1) 和 equal_range(1) 都只看到 1 个，应为 2。GCC 15.1.0、16.1.0、16.2.0 和开发提交 47ed7821b81 的赋值路径都调用同一个 unique 插入函数，判定来自源码阅读。对应上游版本的运行验证为 **UNVERIFIED**。GCC Bugzilla 检索返回 403，是否已有同一缺陷的 PR 为 **MISSING**。PR115285 是相关的哈希插入重构。 [真实 RPM 执行结果](../../tools/bolt/results/task246/e-actual-s2.json) · [版本、提交与源码行](../../tools/bolt/results/task246/e-upstream-status.json)

PR120931 的上游修复为 `bc3ec8684f7111a06fde433bbe57caa385b178af`，只修 C++98 fallback 和增加测试，S1、S2 均缺。deque 的 PR90389 为 `5f44b1776e748a7528020557036740905a11b1df`，map 推导为 `d50171bc07006dfb56cae487d72913e5d2567716` 和 `4794340cd257ece0d197f041812c34c5ac5d50a1`，三者的实现都已在原 S1、S2 中。deque 就地隔离单元素和范围 helper 即可。map 依赖 GCC 14 已带的 tuple traits 与 S0 已有的 utility include。 [PR120931 修复记录](https://gcc.gnu.org/pipermail/libstdc%2B%2B/2025-July/062310.html)

### B/D. 补丁与重放

| 修复 | 根因及上游依据 | 验证 |
| --- | --- | --- |
| S0 0001 多键赋值 | `_Hashtable::operator=(initializer_list)` 误走 unique 插入。多键路径用 `_M_insert_multi_node` 保持相邻，并由 `_Scoped_node` 保留异常清理与节点复用。上游四个 ref 仍有相同调用。 | S0F/S1F 20 项通过，0 项失败。 |
| S0 0002 C++98 fill | PR120931 将通用迭代器分支的 copy helper 改回 fill。Tizen GCC 14.2 的通用迭代器声明仍在 `stl_algobase.h`，所以在 C++98 分支补上该头，并用 GCC 14 测试容器支持的双迭代器构造。 | S0F/S1F 4 项通过，0 项失败。 |
| S0 0003 deque 范围插入 | PR90389 拆分变参 emplace helper，保留既有单元素兼容入口。 | S0F/S1F 8 项通过，0 项失败。 |
| S0 0004 map 推导 | 配对和 tuple traits 统一去除 cv/ref，引用 LWG 4223 的两项上游改动。同步更新四个旧测试的错误预期。 | S0F/S1F 8 项通过，0 项失败。 |
| S0 0005 诊断范围 | 对照上游 r15-9380 删除未配对的 pragma 以及无使用点的宏。 | S0F/S1F 12 项通过，0 项失败。 |

阶段性 `5478a833f78` 编译故障已被 S0 原头的后续提交处理，本轮修正后续提交的多键语义。S1 实际为 S0 之上的 **59** 个提交，base 到 S1 共 **82** 个。继承的 23 个提交见 246d。本次 rebase 的 `f45f937bc` 在 ranges_base.h 有冲突，保留已移入修复系列的实现，三个重叠提交的独有测试保留。重新分配旧 CTAD 测试断言后，第二次重放无冲突且 S1 的最终树不变。英文提交信息的两个机器协作署名与一个托管站点 URL 在本地重放历史中清理，源码树一致。 [重放记录](../../tools/bolt/results/task246/e-rebase.tsv)

### C. stage1 独立审查

S1 用 R 的头文件与 stage1 源码覆盖得到 828 个路径，保留 **SYNTHETIC** 标识。59 项逐 hunk 核对为 **40 个 IDENTICAL、19 个 DIFFERENT-OK**。差异逐项记录了省略的模块入口、特性条件、测试调整与两个本地修补。`_Temporary_buffer` 的活调用均使用新名称，mdspan 的 `__index_type_cast` 已被 stride 初始化使用。S1 从 S0 仍继承多键赋值、C++98 fill 和诊断泄漏，在修正后的公共基线一起消除。未找到需要单独追加 D2 代码补丁的独立 S1 功能缺陷。 [59 项逐行判定](../../tools/bolt/results/task246/e-review-stage1-verdicts.tsv) · [行级差分](../../tools/bolt/results/task246/e-review-stage1-hunks.txt) · [S1 覆盖清单](../../tools/bolt/results/task246/e-overlay-S1.json)

S1 的 flat_map、flat_multimap、flat_set、flat_multiset 及 mdspan 主路径，在 C++23/26 的普通和 debug 模式均通过。mdspan 探针覆盖 extents 及三种 layout。此基线上没有发布 submdspan 宏。flat_map 的排序唯一输入在支持的迭代器入口上精确移动 6 次，S1 与 S1F 的 C++23/26 四种模式结果相同。新五类没有 R 对照类型，其 DWARF 布局比较采用 S1 对 S1F；既有 18 类按 R 核对。 [S1 探针](../../tools/bolt/results/task246/e-features-S1.json) · [布局明细](../../tools/bolt/results/task246/e-layouts.json) · [flat_map 移动计数](../../tools/bolt/results/task246/e-flat-range-moves.json)

#### Stage1 补丁索引

差异的根因和依赖审查见逐行判定。运行测试按 S1F 中被该补丁直接修改的文件标注，其余以最终树的整体验收为依据。

| 补丁 | 改动 | 上游依据 | 验证 |
| --- | --- | --- | --- |
| [0001](../../tools/bolt/results/task246/e-patches/s1/0001-libstdc-Implement-C-23-flat_map-P0429R9.patch) | Implement C++23 <flat_map> (P0429R9) | `92381894b36` `DIFFERENT-OK` | 修改的运行用例 2 PASS |
| [0002](../../tools/bolt/results/task246/e-patches/s1/0002-libstdc-Implement-C-23-flat_set-P1222R4.patch) | Implement C++23 <flat_set> (P1222R4) | `e3fab345064` `DIFFERENT-OK` | 修改的运行用例 2 PASS |
| [0003](../../tools/bolt/results/task246/e-patches/s1/0003-libstdc-Fix-flat_foo-insert_range-for-non-common-ran.patch) | Fix flat_foo::insert_range for non-common ranges [PR118156] | `a9172b107a2` `IDENTICAL` | 修改的运行用例 4 PASS |
| [0004](../../tools/bolt/results/task246/e-patches/s1/0004-libstdc-Support-maps-deduction-from_range-of-tuples.patch) | Support maps deduction from_range of tuples. | `d50171bc070` `DIFFERENT-OK` | 修改的运行用例 2 PASS |
| [0005](../../tools/bolt/results/task246/e-patches/s1/0005-libstdc-Fix-handling-of-common-cpp20-only-ranges-for.patch) | Fix handling of common cpp20-only ranges for flat sets [PR119415] | `4d1b1969566` `IDENTICAL` | 修改的运行用例 2 PASS |
| [0006](../../tools/bolt/results/task246/e-patches/s1/0006-libstdc-Check-presence-of-iterator_category-for-flat.patch) | Check presence of iterator_category for flat_sets insert_range [PR119415] | `272d26d519f` `IDENTICAL` | 修改的运行用例 2 PASS |
| [0007](../../tools/bolt/results/task246/e-patches/s1/0007-libstdc-Avoid-redundant-value_type-object-in-flat_se.patch) | Avoid redundant value_type object in flat_set::emplace [PR119620] | `2a36d22ab52` `IDENTICAL` | 修改的运行用例 2 PASS |
| [0008](../../tools/bolt/results/task246/e-patches/s1/0008-libstdc-Increase-timeouts-for-format-and-flat_maps-t.patch) | Increase timeouts for format and flat_maps tests | `45cd8a836fb` `DIFFERENT-OK` | 修改的运行用例 2 PASS |
| [0009](../../tools/bolt/results/task246/e-patches/s1/0009-libstdc-Strip-reference-and-cv-qual-in-range-deducti.patch) | Strip reference and cv-qual in range deduction guides for maps. | `4794340cd25` `DIFFERENT-OK` | 修改的运行用例 2 PASS |
| [0010](../../tools/bolt/results/task246/e-patches/s1/0010-libstdc-Fix-availability-of-std-erase_if-std-flat_fo.patch) | Fix availability of std::erase_if(std::flat_foo) [PR119427] | `aa93272cfd2` `IDENTICAL` | 修改的运行用例 4 PASS |
| [0011](../../tools/bolt/results/task246/e-patches/s1/0011-libstdc-Fix-tuple-pair-confusion-with-std-erase_if-f.patch) | Fix tuple/pair confusion with std::erase_if(flat_map) [PR120465] | `589b27ec576` `IDENTICAL` | 修改的运行用例 2 PASS |
| [0012](../../tools/bolt/results/task246/e-patches/s1/0012-libstdc-Compare-keys-and-values-separately-in-flat_m.patch) | Compare keys and values separately in flat_map::operator== | `ad96f0344ad` `IDENTICAL` | S1F 整体回归 |
| [0013](../../tools/bolt/results/task246/e-patches/s1/0013-libstdc-Fix-flat_map-operator-for-const-lvalue-keys-.patch) | Fix flat_map::operator[] for const lvalue keys [PR120432] | `91ed3248ce2` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0014](../../tools/bolt/results/task246/e-patches/s1/0014-libstdc-Inconsistent-const-in-flat_map-s-value_type-.patch) | Inconsistent const in flat_map's value_type [PR122921] | `3e02f86cd13` `IDENTICAL` | 修改的运行用例 2 PASS |
| [0015](../../tools/bolt/results/task246/e-patches/s1/0015-libstdc-Fix-incorrect-move-in-flat_map-_M_try_emplac.patch) | Fix incorrect move in flat_map::_M_try_emplace [PR125374] | `6d114645fa1` `DIFFERENT-OK` | 修改的运行用例 1 PASS |
| [0016](../../tools/bolt/results/task246/e-patches/s1/0016-libstdc-Fix-suboptimal-complexity-of-flat_map-_M_ins.patch) | Fix suboptimal complexity of flat_map::_M_insert | `457c7bb2d3d` `IDENTICAL` | S1F 整体回归 |
| [0017](../../tools/bolt/results/task246/e-patches/s1/0017-libstdc-Optimize-flat_map-range-insertion-for-pair-l.patch) | Optimize flat_map range insertion for pair-like elements | `f678da4a993` `DIFFERENT-OK` | S1F 整体回归 |
| [0018](../../tools/bolt/results/task246/e-patches/s1/0018-libstdc-Add-header-mdspan-to-the-build-system.patch) | Add header mdspan to the build-system. | `4c9eef71db5` `IDENTICAL` | S1F 整体回归 |
| [0019](../../tools/bolt/results/task246/e-patches/s1/0019-libstdc-Implement-std-extents-PR107761.patch) | Implement std::extents [PR107761]. | `a33b5db97c4` `DIFFERENT-OK` | S1F 整体回归 |
| [0020](../../tools/bolt/results/task246/e-patches/s1/0020-libstdc-Add-tests-for-std-extents.patch) | Add tests for std::extents. | `0deefb93000` `IDENTICAL` | 修改的运行用例 5 PASS |
| [0021](../../tools/bolt/results/task246/e-patches/s1/0021-libstdc-Fix-class-mandate-for-extents.patch) | Fix class mandate for extents. | `0babc6f29f7` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0022](../../tools/bolt/results/task246/e-patches/s1/0022-libstdc-Fix-bug-in-default-ctor-of-extents.patch) | Fix bug in default ctor of extents. | `e46c5b32194` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0023](../../tools/bolt/results/task246/e-patches/s1/0023-libstdc-Improve-naming-whitespace-and-silence-warnin.patch) | Improve naming, whitespace and silence warnings for extents. | `86104c51bbf` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0024](../../tools/bolt/results/task246/e-patches/s1/0024-libstdc-Implement-layout_left-from-mdspan.patch) | Implement layout_left from mdspan. | `71493a47314` `DIFFERENT-OK` | S1F 整体回归 |
| [0025](../../tools/bolt/results/task246/e-patches/s1/0025-libstdc-Add-tests-for-layout_left.patch) | Add tests for layout_left. | `8a8672c957e` `IDENTICAL` | 修改的运行用例 3 PASS |
| [0026](../../tools/bolt/results/task246/e-patches/s1/0026-libstdc-Implement-layout_right-from-mdspan.patch) | Implement layout_right from mdspan. | `f40f96bcf25` `DIFFERENT-OK` | S1F 整体回归 |
| [0027](../../tools/bolt/results/task246/e-patches/s1/0027-libstdc-Add-tests-for-layout_right.patch) | Add tests for layout_right. | `5b9edf2d37d` `IDENTICAL` | 修改的运行用例 3 PASS |
| [0028](../../tools/bolt/results/task246/e-patches/s1/0028-libstdc-Implement-layout_stride-from-mdspan.patch) | Implement layout_stride from mdspan. | `4fc47a8913f` `DIFFERENT-OK` | S1F 整体回归 |
| [0029](../../tools/bolt/results/task246/e-patches/s1/0029-libstdc-Add-tests-for-layout_stride.patch) | Add tests for layout_stride. | `4e3dbecb90d` `IDENTICAL` | 修改的运行用例 4 PASS |
| [0030](../../tools/bolt/results/task246/e-patches/s1/0030-libstdc-Make-layout_left-layout_stride-noexcept.patch) | Make layout_left(layout_stride) noexcept. | `1620e1ac8f5` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0031](../../tools/bolt/results/task246/e-patches/s1/0031-libstdc-Uglify-__mapping_alike-template-parameter-an.patch) | Uglify __mapping_alike template parameter and fix test and typo in comment. | `90f7bbfe221` `IDENTICAL` | S1F 整体回归 |
| [0032](../../tools/bolt/results/task246/e-patches/s1/0032-libstdc-Implement-default_accessor-from-mdspan.patch) | Implement default_accessor from mdspan. | `d0561362e90` `DIFFERENT-OK` | 修改的运行用例 1 PASS |
| [0033](../../tools/bolt/results/task246/e-patches/s1/0033-libstdc-Use-template-keyword-in-__mapping_of-alias-t.patch) | Use template keyword in __mapping_of alias template | `9450fb705ca` `IDENTICAL` | S1F 整体回归 |
| [0034](../../tools/bolt/results/task246/e-patches/s1/0034-libstdc-Check-prerequisites-of-layout_-operator.patch) | Check prerequisites of layout_*::operator(). | `4d86e4cda01` `IDENTICAL` | S1F 整体回归 |
| [0035](../../tools/bolt/results/task246/e-patches/s1/0035-libstdc-Check-prerequisite-of-extents-extents.patch) | Check prerequisite of extents::extents. | `74ddf1792ae` `IDENTICAL` | S1F 整体回归 |
| [0036](../../tools/bolt/results/task246/e-patches/s1/0036-libstdc-Restructure-mdspan-tests-to-reuse-IntLike.patch) | Restructure mdspan tests to reuse IntLike. | `45b81ebf781` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0037](../../tools/bolt/results/task246/e-patches/s1/0037-libstdc-Implement-__mdspan-__size.patch) | Implement __mdspan::__size. | `aa961cae42e` `IDENTICAL` | S1F 整体回归 |
| [0038](../../tools/bolt/results/task246/e-patches/s1/0038-libstdc-Implement-mdspan-and-tests-PR107761.patch) | Implement mdspan and tests [PR107761]. | `b7b8eb90aba` `DIFFERENT-OK` | 修改的运行用例 1 PASS |
| [0039](../../tools/bolt/results/task246/e-patches/s1/0039-libstdc-Set-feature-test-macro-for-complete-C-23-mds.patch) | Set feature test macro for complete C++23 mdspan [PR107761]. | `7b3b315e480` `DIFFERENT-OK` | S1F 整体回归 |
| [0040](../../tools/bolt/results/task246/e-patches/s1/0040-libstdc-Validate-user-provided-stride-values-for-lay.patch) | Validate user-provided stride values for layout_stride. | `0bcb57a2294` `IDENTICAL` | S1F 整体回归 |
| [0041](../../tools/bolt/results/task246/e-patches/s1/0041-libstdc-Assert-that-produced-layout_stride-mapping-i.patch) | Assert that produced layout_stride::mapping is unique. | `1a4d8dc0d2d` `DIFFERENT-OK` | S1F 整体回归 |
| [0042](../../tools/bolt/results/task246/e-patches/s1/0042-libstdc-Correct-implementation-of-uniqueness-check-f.patch) | Correct implementation of uniqueness check for layout_stride::mapping. | `0b3c5e87f6c` `IDENTICAL` | S1F 整体回归 |
| [0043](../../tools/bolt/results/task246/e-patches/s1/0043-libstdc-Fix-std-deque-emplace-calling-wrong-_M_inser.patch) | Fix std::deque::emplace calling wrong _M_insert_aux [PR90389] | `5f44b1776e7` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0044](../../tools/bolt/results/task246/e-patches/s1/0044-libstdc-fix-element-construction-in-std-deque-emplac.patch) | fix element construction in std::deque::emplace [PR118087] | `52d702d72af` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0045](../../tools/bolt/results/task246/e-patches/s1/0045-libstdc-Directly-implement-ranges-heap-algos-PR10079.patch) | Directly implement ranges::heap algos [PR100795] | `a148b037780` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0046](../../tools/bolt/results/task246/e-patches/s1/0046-libstdc-Directly-implement-ranges-sort-PR100795.patch) | Directly implement ranges::sort [PR100795] | `92417c38736` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0047](../../tools/bolt/results/task246/e-patches/s1/0047-libstdc-Directly-implement-ranges-inplace_merge-PR10.patch) | Directly implement ranges::inplace_merge [PR100795] | `9d3467a14bb` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0048](../../tools/bolt/results/task246/e-patches/s1/0048-libstdc-Directly-implement-ranges-stable_sort-PR1007.patch) | Directly implement ranges::stable_sort [PR100795] | `04c597c0549` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0049](../../tools/bolt/results/task246/e-patches/s1/0049-libstdc-Directly-implement-ranges-stable_partition-P.patch) | Directly implement ranges::stable_partition [PR100795] | `07832a52053` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0050](../../tools/bolt/results/task246/e-patches/s1/0050-libstdc-Directly-implement-ranges-nth_element-PR1007.patch) | Directly implement ranges::nth_element [PR100795] | `d06373fa348` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0051](../../tools/bolt/results/task246/e-patches/s1/0051-libstdc-Directly-implement-ranges-sample-PR100795.patch) | Directly implement ranges::sample [PR100795] | `4fc387e2f69` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0052](../../tools/bolt/results/task246/e-patches/s1/0052-libstdc-Directly-implement-ranges-shuffle-PR100795.patch) | Directly implement ranges::shuffle [PR100795] | `b4aadc60154` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0053](../../tools/bolt/results/task246/e-patches/s1/0053-libstdc-Make-__max_size_type-and-__max_diff_type-str.patch) | Make __max_size_type and __max_diff_type structural | `1f402fe23b0` `IDENTICAL` | 修改的运行用例 1 PASS |
| [0054](../../tools/bolt/results/task246/e-patches/s1/0054-libstdc-do-not-use-an-unreserved-name-in-_Temporary_.patch) | do not use an unreserved name in _Temporary_buffer [PR119496] | `c9a6c1b5a76` `IDENTICAL` | S1F 整体回归 |
| [0055](../../tools/bolt/results/task246/e-patches/s1/0055-libstdc-Fix-return-value-of-vector-insert_range.patch) | Fix return value of vector::insert_range | `ee797739606` `DIFFERENT-OK` | S1F 整体回归 |
| [0056](../../tools/bolt/results/task246/e-patches/s1/0056-libstdc-Fix-std-vector-bool-emplace-to-forward-param.patch) | Fix std::vector<bool>::emplace to forward parameter | `f1c844be520` `IDENTICAL` | S1F 整体回归 |
| [0057](../../tools/bolt/results/task246/e-patches/s1/0057-libstdc-Simplify-nullary-_Flat_set_impl-_M_try_empla.patch) | Simplify nullary _Flat_set_impl::_M_try_emplace overload | `11de186f024` `DIFFERENT-OK` | S1F 整体回归 |
| [0058](../../tools/bolt/results/task246/e-patches/s1/0058-libstdc-Add-__mdspan-__index_type_cast-for-layout_st.patch) | Add __mdspan::__index_type_cast for layout_stride validation | 本地适配 `DIFFERENT-OK` | S1F 整体回归 |
| [0059](../../tools/bolt/results/task246/e-patches/s1/0059-libstdc-Adjust-remaining-_Temporary_buffer-requested.patch) | Adjust remaining _Temporary_buffer::requested_size caller | 本地适配 `DIFFERENT-OK` | S1F 整体回归 |

### E. 最终验收

两个系列在全新的工作树顺序执行 git am，并与候选分支逐文件一致。S0F 的四个旧推导用例使用经更新的标准预期重跑。S1F 的重放将这些断言更新与修复归入同一提交，fresh `git am` 得到的树与 `fix/s1` 相同。 [两次树对象校验](../../tools/bolt/results/task246/e-apply.tsv)

| E4 条件 | 结果 |
| --- | --- |
| 版本化导出增删均为 0 | PASS，47 个源在各组编译。 |
| S0 五类和 S1 继承缺陷回归 | PASS，已应用的 S0F/S1F 上覆盖 C++98 至 C++26 的适用模式。 |
| Testsuite 无新增失败 | PASS，见下表。 |
| 专项行为、混合链接和布局与对照一致 | PASS，检查同键相邻、布局、ASan、mdspan 和 flat 容器。 |
| 新增测试修前失败、修后通过 | PASS，包括 R 正对照在内共 108 个结果。 |

| 测试树 | 通过 | 与 R 同样失败 | 新增失败 | 目标缺失 |
| --- | ---: | ---: | ---: | ---: |
| S1 | 839 | 15 | 0 | 5 |
| S0F | 790 | 20 | 0 | 5 |
| S1F | 846 | 15 | 0 | 5 |

S0F 运行原 813 项加 2 个新增运行测试。S1 的扩展集合为 859 项，S1F 为 866 项。新增的编译检查和全模式回归另计。4 个 ia32 测试与 1 个 stacktrace 测试缺参考环境中的有效目标。

[验收总表](../../tools/bolt/results/task246/e-acceptance.json) · [S0F 测试明细](../../tools/bolt/results/task246/e-testsuite-S0F.tsv) · [S1 测试明细](../../tools/bolt/results/task246/e-testsuite-S1.tsv) · [S1F 测试明细](../../tools/bolt/results/task246/e-testsuite-S1F.tsv) · [新增回归](../../tools/bolt/results/task246/e-added-regressions.json) · [语言模式和 ASan](../../tools/bolt/results/task246/e-modes-and-asan.json) · [246d 原复现](../../tools/bolt/results/task246/e-existing-focused.json) · [版本化导出](../../tools/bolt/results/task246/e-symbols.json)

同一 60 TU 均用固定参考 clang 和 G4 参数重放。分母分别为每组共同可评分分支以及全 D fdata 分支。结果衡量机器码变化，BOLT 的实际 stale 门禁仍为 **UNVERIFIED**。

| 组别 | 可比较 TU | 改变函数（按 TU） | 可评分分支权重 | 全 D fdata 权重 |
| --- | ---: | ---: | ---: | ---: |
| R → S0 | 60/60 | 447 | 28.4313% | 18.1813% |
| R → S1 | 60/60 | 447 | 28.4313% | 18.1813% |
| S0 → S1 | 60/60 | 0 | 0.0000% | 0.0000% |
| S0 → S0F | 60/60 | 0 | 0.0000% | 0.0000% |
| S1 → S1F | 60/60 | 0 | 0.0000% | 0.0000% |
| R → S0F | 60/60 | 447 | 28.4313% | 18.1813% |
| R → S1F | 60/60 | 447 | 28.4313% | 18.1813% |

[汇总](../../tools/bolt/results/task246/e-replay-summary.json) · [逐 TU 数据](../../tools/bolt/results/task246/e-replay-pairs.tsv)

### UNRESOLVED 和验证边界

- 上游 GCC 15/16/当前开发版的多键问题由源码确认路径，运行复现 **UNVERIFIED**。Bugzilla 无法确认是否已有对应报告。英文说明内附独立草稿。
- 精确的 S0/S1 安装产物核对 **UNVERIFIED**，使用 SYNTHETIC 头，混合链接使用 R 的运行库。armv7l 核对限于布局对象。
- 此回移维护基线的模块接口和 submdspan 未作为已验证接口，模块编译与 submdspan 运行 **UNVERIFIED**。


[英文补丁说明和上游问题草稿](246e_patch_notes_en.md)
