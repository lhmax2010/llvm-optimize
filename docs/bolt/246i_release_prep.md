# GCC 14.2 libstdc++ v3 发布准备

## 结论

建议以 **L1 v3 的 23 个补丁**作为范围回移的修复集。21 个归 A，另有 2 个 B 类是必需依赖。L1-opt 的 6 个补丁包括 4 个既有缺陷修复和 2 个优化。L2 的 77 个补丁可以单独接在 L1 v3 之后，也可以接在可选层之后。两条路径均已用导出邮件从 S0 无冲突应用。

L1F3 实际构建的 libstdc++.so 与 246h 的 R 导出、版本节点和 ABI 检查结果一致。四个端点的 E3 直接测试均无新增失败，246d 导出检查和两架构布局一致。上游 gcc-16 选测仍有 38 项失败，尚未逐项归因。完整发布验收仍为 UNVERIFIED。

**llvm 样本。** L1F3 相对 S0 的可比机器码完全相同。直接比较，变化 0 个函数，变化分支权重 0，占可比权重 0.000000%、全 D 权重 0.000000%。PGO 失配唯一名从 70 变为 70。在 L1F3 上加入 L1-opt，直接比较，变化 304 个函数，变化分支权重 3,732,127,354，占可比权重 6.359999%、全 D 权重 4.067103%，失配名净变化 +1。以 S0 为固定基线，变化函数净增量为 +304，变化权重净增量为 +3,732,127,354。两种增量分别衡量两树之间的差异和相对同一基线的净变化。

## 范围与依赖

R 为 GCC 14.2 的 49c5060508c，S0 为 0d24f8c06f5。A 类修复回移实现或随附测试，B 类在 R 已有，C 类只涉及性能或清理。按问题来源分类，落在哪个系列另列。混合改动保留完整上游修复，例如 v2 0013 同时覆盖旧构造函数与 L1 的 from_range。特性宏和诊断状态回退按可观察的构建问题归 A。v2 0024 即使恢复了回移前的性能，也按纯优化归 C。

两个 B 类依赖留在主线。试排时移除 0003，L2 0043 的 _M_emplace_aux 上下文无法应用。S0 的单遍 insert_range 也已使用这个名字，见 g3-prereq.json。另一项在应用时没有冲突，但 L2 0009 的 unordered_map 与 unordered_multimap 推导测试实际需要 0023。用同一份 L2 测试源码对照初排的精简和完整头，C++17、20、23 共 6 项从 FAIL 转为 PASS。无序容器构造重载由 0023 提供，见 g3-dependency.tsv。因此把它从初排可选组调回主线，再从 S0 重新导出、应用并重放。另一次用例复核暴露了 v2 0015 的范围依赖。它也修复旧 emplace，但 L1 带入的单遍输入构造直接使用该路径，G12b 是随回移交付的用例。按新接口的正确性归 A，详见 g3-forwarding.tsv。调整后重新导出、应用，重跑受影响的 profile 和真实构建。其余 B、C 均在 L1-opt。

| v2 | 类 | v3 | 依据 |
| --- | --- | --- | --- |
| 0001 | A | l1 0001 | 0d24f8c06 改写初始化列表赋值，无序多键容器误用唯一键插入。R 不走这条路径。 |
| 0002 | A | l1 0002 | fba5a5e88 重写 uninitialized_fill 后 C++98 的窄字符回退错误，R 无新分派。 |
| 0003 | B | l1 0003 | R 已有 PR90389 的变参重载冲突。S0 的 deque.tcc 第 940 行已调用缺失的 _M_emplace_aux，L2 0043 PR118087 又直接修改它。去掉 0003 后该补丁无法应用，故保留在 L1。 |
| 0004 | A | l1 0004 | 43d847c42 引入 from_range 的键和值别名，R 无这组推导。合并的迭代器修正也影响旧模式。 |
| 0005 | A | l1 0005 | 036bf44b8 的 ranges_base.h 适配泄漏诊断状态，R 无此处非配对 push。 |
| 0006 | A | l1 0006 | 6a021d117 新增的 deque::insert_range 有前向和单遍两条路径，R 没有该接口。补测 S0 对缺失 helper 的调用。 |
| 0007 | A | l1 0007 | L1 初始化列表复用节点后遇 rehash 抛异常会失去所有权，R 的赋值实现不同。 |
| 0008 | A | l1 0008 | L1 哈希插入重构在 erase 前遗留多余的诊断 pop，R 未破坏包含者设置。 |
| 0009 | A | l1 0009 | 036bf44b8 调整容器特性宏时额外请求了无关宏，R 无此请求组合。 |
| 0010 | A | l1 0010 | a9e35e4a3 新增 vector(from_range) 的清理守卫不能常量求值，R 没有该构造函数。 |
| 0011 | A | l1 0011 | a9e35e4a3 新构造路径中分配守卫与基类重复释放，R 没有该构造路径。主修复为 PR120367。 |
| 0012 | A | l1 0012 | 9f9e549aa 随 range 接口带入的 priority_queue 测试漏含 algorithm，R 无对应测试。 |
| 0013 | A | l1 0013 | R 的旧长度构造也受影响，a9e35e4a3 新增的 vector&lt;bool>(from_range) 同样绕过检查。上游统一修正两个入口，保留完整提交。 |
| 0014 | A | l1 0014 | 3714bd73e 和 68b43d9b5 新增多键 insert_range 的距离不能隐式转成 rehash 参数，R 无该入口。 |
| 0015 | A | l1 0015 | R 已有 emplace 转发缺陷，但 a9e35e4a3 的新单遍 insert_range 经 vector(from_range) 直接调用 emplace_back(*__first)。缺少此修复时 L1 和 L2 的随附测试 G12b 都失败，因此是 L1 范围实现的必要修复。 |
| 0016 | A | l1 0016 | a9e35e4a3 引入的 vector::insert_range 返回推进后的迭代器，R 无该接口。 |
| 0017 | A | l1 0017 | L1 新增 vector 范围插入在长度为零时自移动，R 没有该范围接口。 |
| 0018 | A | l1 0018 | L1 新增 append_range 扩容使重叠来源失效，R 没有该接口。调试迭代器失效检测随主修复调整。 |
| 0019 | A | l1 0019 | e271088cb 引入 __is_key_type&lt;pair&lt;_Args...>> 快路径，R 无此优化。set 的 pair 键被误判。 |
| 0020 | A | l1 0020 | a9e35e4a3 与 6a021d117 新增范围推导指引漏约束分配器，R 无对应指引。 |
| 0021 | B | l1-opt 0001 | R 的 deque::_M_range_insert_aux 已将零距离迭代器对交给中间插入。S0 的 insert_range 前向分支明确判断 __n != 0，单遍分支只循环非空输入。 |
| 0022 | A | l1 0021 | cddd91bb3 引入的 _UninitDestroyGuard 在 C++17 不能销毁数组，R 没有该守卫。 |
| 0023 | B | l1 0022 | R 缺迭代器对或初始化列表加分配器的构造。c8bebd614 只增 from_range 重载，本补丁完成 LWG2713 的另一部分，没有修改回移的重载。L2 0009 的两份 deduction.cc 直接构造 (first,last,alloc)，因此保留在 L1。 |
| 0024 | C | l1-opt 0002 | fba5a5e88 重构后恢复 deque 分段复制快路径并清理未用变量，改善性能，无正确性修复。 |
| 0025 | B | l1-opt 0003 | R 的 forward_list::assign 已用右值目标判断可赋值性，旧代码也会误选已删除的左值赋值操作。 |
| 0026 | B | l1-opt 0004 | R 两种哈希缓存策略的默认局部迭代器已漏初始化桶成员，复制奇异迭代器会读取未初始化值。 |
| 0027 | B | l1-opt 0005 | R 的表相等比较已经跨表使用缓存 hash code，带不同种子的哈希器可得错误结果。 |
| 0028 | A | l1 0023 | fba5a5e88 的原始内存算法增加触发 -Wclass-memaccess 的内建调用。局部屏蔽该回移引入的误诊，避免 -Werror 构建回退。 |
| 0029 | C | l1-opt 0006 | R 的 basic_string::_M_set_length 也先写长度。交换长度与结尾字符的写入顺序只影响优化和机器码。 |

## 应用与邮件核对

在两个全新 S0 工作树中用 git am 直接应用，未启用三方合并。分别验证 L1 → L1-opt → L2 和 L1 → L2。含可选层的两个端点与 v2 对应树逐对象一致。g3-am.json 记录应用提交和树。g3-am-trees.tsv 按两条路径逐项核对 206 个中间树、作者、时间和完整提交说明。

| 树 | 顺序 | 累计提交 | Git tree | 结果 |
| --- | --- | --- | --- | --- |
| L1F3 | l1 | 23 | `63c3ac9a7c840f9a358baac5ed2d50af0b4daf9e` | PASS |
| L1F3opt | l1 → l1-opt | 29 | `11a3fa5939acb891696744880923fc191f8bacca` | PASS |
| L2F3 | l1 → l2 | 100 | `813e87d7c5505ea8641271033238a56df38afd61` | PASS |
| L2F3opt | l1 → l1-opt → l2 | 106 | `47786af39e9a2308ec3152be258df387d35a1268` | PASS |

补丁与英文说明位于 tools/bolt/results/task246/g3-patches/{l1,l1-opt,l2}/。每层按编号应用 *.patch，0000-cover-letter.txt 单独阅读。标题及来源见 g3-titles.tsv，邮件 SHA-256 与正文审计见 g3-audit.tsv。

## llvm profile 重放

使用 246 的 tu-selection.json 和 actual-g4-plan.json 逐项匹配 g4_index，五组各重新编译 60 个翻译单元。Clang 22.1.8-3.1、D clang.profdata 与原命令计划的 SHA-256 已对照 replay-inputs.json，详见 g3-replay-inputs.json。R 为原安装头，S0 为 SYNTHETIC，S0F 取 246e 的 release-headers。L1F3 和 L1F3opt 用实际 git am 结果覆盖 R 安装头，均为 SYNTHETIC。其余源文件、构建路径、sysroot、生成头与参数固定。

按翻译单元和规范化函数名取交集。比较 fat ThinLTO 原生对象中屏蔽重定位字段后的机器码哈希集合。单边出现的函数另计，跨翻译单元同名函数分别计数。权重按 tu-weighted-functions.tsv 关联，可比列以两组共有函数关联的 D 分支权重为分母，全 D 列以全部 91,763,768,351 为分母。PGO 列为右侧整组 60 个单元中 hash mismatch 函数名的并集。详见 g3-replay.csv 和 g3-replay-detail.csv。

| 基线 | 头文件 | 可比函数 | 变化函数 | 单边函数 | 可比权重 | 变化权重 | 占可比 | 占全 D | PGO 唯一名 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R | R | 22,024 | 0 | 0 | 58,681,259,965 | 0 | 0.000000% | 0.000000% | 58 |
| R | S0 | 21,993 | 447 | 51 | 58,681,259,965 | 16,683,832,535 | 28.431279% | 18.181285% | 70 |
| R | L1F3 | 21,993 | 447 | 51 | 58,681,259,965 | 16,683,832,535 | 28.431279% | 18.181285% | 70 |
| R | L1F3opt | 21,993 | 726 | 51 | 58,681,259,965 | 18,938,736,939 | 32.273910% | 20.638578% | 71 |
| R | S0F | 21,993 | 447 | 51 | 58,681,259,965 | 16,683,832,535 | 28.431279% | 18.181285% | 70 |
| S0 | R | 21,993 | 447 | 51 | 58,681,259,965 | 16,683,832,535 | 28.431279% | 18.181285% | 58 |
| S0 | S0 | 22,013 | 0 | 0 | 58,681,259,965 | 0 | 0.000000% | 0.000000% | 70 |
| S0 | L1F3 | 22,013 | 0 | 0 | 58,681,259,965 | 0 | 0.000000% | 0.000000% | 70 |
| S0 | L1F3opt | 22,013 | 304 | 0 | 58,681,259,965 | 3,732,127,354 | 6.359999% | 4.067103% | 71 |
| S0 | S0F | 22,013 | 0 | 0 | 58,681,259,965 | 0 | 0.000000% | 0.000000% | 70 |
| L1F3 | L1F3opt | 22,013 | 304 | 0 | 58,681,259,965 | 3,732,127,354 | 6.359999% | 4.067103% | 71 |

对照组 S0F 相对 S0 变化 0 个函数，变化分支权重 0，占可比权重 0.000000%、全 D 权重 0.000000%。以 R 为基线，L1F3 与 S0 的变化函数数之差为 +0，变化分支权重之差为 +0。以上统计反映抽样目标文件的变化。链接、最终地址布局及 BOLT stale 比例仍为 UNVERIFIED。L1-opt 含 v2 0029，交换 std::string 长度和终止符的写入顺序会改变内联机器码。六个补丁一起测量，不能把整组差异全部归因于 0029。对使用 BOLT profile 的 llvm，启用前应复核最终二进制的 profile 匹配情况。

## 真实构建与 ABI

只构建 L1F3，复用 246h 的 R 动态库和 h-R-{abi,symbols}.json。两边都复核了提交与库文件 SHA-256。沿用 246h 的 x86_64-tizen-linux-gnu 宿主、目标及构建三元组、打包的数学库和 spec 配置，C/C++、非 bootstrap、禁用 multilib，目标为 all-gcc 和 all-target-libstdc++-v3。沿用宿主 glibc、zlib 及 -O2，完整 RPM 环境为 UNVERIFIED。探针经 ldd 确认实际加载新库。

| 构建 | 导出名 | 带版本条目 | 版本名 | 版本节点 | make check-abi 退出码 | 直接检查退出码 |
| --- | --- | --- | --- | --- | --- | --- |
| R | 6059 | 6086 | 49 | 53 | 0 | 0 |
| L1F3 | 6059 | 6086 | 49 | 53 | 0 | 0 |

readelf 读取已定义且可见的动态符号。裸名、含 @ 或 @@ 的条目、类型、绑定、可见性、版本名和版本节点的增加及删除均为 0，父节点顺序一致。结果见 g3-h-comparison.json。runtest 状态为 MISSING。make 规则可忽略缺少 runtest 的错误，另运行 extract_symvers 并用新编译的 testsuite_abi_check --check-verbose 对照 x86_64 历史基线，退出码与 R 均为 0。没有据此认定完整 DejaGnu 通过。

## 用例和 E3

L1F3opt 表示 L1F3 加可选系列，L2F3 表示直接在 L1F3 上应用 L2，L2F3opt 表示依次应用 L1、可选系列和 L2。g3-before.tsv 与 g3-final.tsv 按树记录结果，g3-case-pairs.tsv 给出逐项对照。默认基线为 S0F、S1F，G8multi 取 S0，H7 用原损坏中间态。G7、G12 取各树随附测试。另测 R 和 S0 作为对照。H10 的编译探针与源码检查分列，单独检查确认 S1F 中的休眠宏引用在 L2F3 已删除。G13 无独立源码及基线，单独复现为 UNVERIFIED。

| 树 | 用例 PASS | FAIL → PASS | 原已 PASS | 仍 FAIL | 未通过项 |
| --- | --- | --- | --- | --- | --- |
| L1F3 | 30 | 25 | 5 | 0 | 无 |
| L1F3opt | 30 | 25 | 5 | 0 | 无 |
| L2F3 | 38 | 35 | 3 | 0 | 无 |
| L2F3opt | 38 | 35 | 3 | 0 | 无 |

G6b 在 R 已失败。G6b 与 G12b 均需要 v2 0015 的右值转发，完整与精简路径都覆盖了它。G6a 的插入返回值由主系列修复。H5 的分配器构造因 L2 依赖随主系列交付。

| 树 | E3 PASS | R-FAIL | MISSING | 新增 FAIL | 导出增 / 删 |
| --- | --- | --- | --- | --- | --- |
| L1F3 | 802 | 20 | 5 | 0 | 0 / 0 |
| L1F3opt | 807 | 20 | 5 | 0 | 0 / 0 |
| L2F3 | 922 | 15 | 5 | 0 | 0 / 0 |
| L2F3opt | 927 | 15 | 5 | 0 | 0 / 0 |

E3 沿用 246e 的直接编译运行集合及本树扩展。R-FAIL 表示 R 也失败，MISSING 表示目标或测试前提不可用。逐文件结果见 g3-testsuite-*.tsv。246d 方法固定 R 编译器和打包命令，重放 47/47 个源文件，再用 GNU ld 施加版本脚本，详见 g3-symbols.json。x86_64 与 qemu-arm 下的 armv7l 均从 C++17、23 的 DWARF 读取 18 项既有类型。L2 的 5 项新增类型在 C++23 与 S1 对照，详见 g3-layouts.json。

| 检查 | PASS | FAIL |
| --- | --- | --- |
| L1F3 稳定排序混合链接 | 8 | 0 |
| L1F3opt 稳定排序混合链接 | 8 | 0 |
| L2F3 稳定排序混合链接 | 8 | 0 |
| L2F3opt 稳定排序混合链接 | 8 | 0 |
| L1F3 已有专项 | 13 | 0 |
| L1F3 语言模式与双向混合 ASan | 14 | 0 |
| L1F3 新增回归及预期负例 | 26 | 0 |
| L2F3 已有专项 | 13 | 0 |
| L2F3 语言模式与双向混合 ASan | 14 | 0 |
| L2F3 新增回归及预期负例 | 26 | 0 |
| L2F3 features-L2F3 | 4 | 0 |
| L2F3 flat-range-moves | 4 | 0 |
| 布局对照 | 24 | 0 |
| L2F3opt 新增类型与 S1 | 2 | 0 |
| L1F3 本层回归文件 | 38 | 0 |
| L1F3opt 本层回归文件 | 6 | 0 |
| L2F3 本层回归文件 | 79 | 0 |

各层回归以该层相对父层增改的测试文件为单位，三个集合分别为 38、6、79 项。E3 两个可选端点各多执行 5 个可运行文件，其余文件按自身指令编译。混合链接覆盖两个对象顺序、有无临时缓冲区及 C++20/23。R 系列探针退出状态见 g3-probes-*.json。R7 是 R 同样存在的 experimental/socket 接口问题，R5 预期编译拒绝，R9 使用旧 pair 分配器会受到推导变化影响。第一层没有第二层的直接 ranges 算法实现。负例精确诊断匹配为 UNVERIFIED。

### 编译检查

| 系列 | 中间编译成功 | 拒绝 | R 同样按语言版本拒绝 |
| --- | --- | --- | --- |
| l1 | 177 | 13 | 13 |
| l1-opt | 32 | 3 | 3 |
| l2 | 469 | 1 | 1 |

逐提交检查改动所对应的公开入口，采用 GNU++98/11/17/20/23。C++98 对 C++11 专有头的拒绝逐项与 R 对照，见 g3-legacy-gates.tsv。严格 C++20/23/26 下另以 -Wall -Wextra -Wpedantic -Wsystem-headers 检查独立包含，诊断逐条见 g3-new-diagnostics.tsv。既有失败包括依赖包含顺序的内部头。

| 树 | 独立包含失败 | 新增失败 | 新增警告次数 | 错误诊断增量 |
| --- | --- | --- | --- | --- |
| L1F3 | 59 | 0 | 57 | 463 |
| L2F3 | 59 | 0 | 102 | 496 |

### 上游发布分支选测

| 分支 | 树 | 首轮 PASS | 含测试工具适配 PASS | 仍 FAIL |
| --- | --- | --- | --- | --- |
| gcc15 | L1F3 | 39 | 39 | 10 |
| gcc15 | L2F3 | 41 | 41 | 8 |
| gcc16 | L2F3 | 23 | 149 | 38 |

沿用 246g2 固定分支快照与选测集合。g3-release-comparison.tsv 区分原样、本地测试工具、兼容头、旧层对照和调整预期，调整预期不计入 PASS。gcc-16 仍有失败，尚未逐个归因。flat 容器的特性宏为 202511L，要求恰好 202207L 的旧测试不匹配。C++26 constexpr flat 容器、padded layouts、submdspan 和 mdspan::at 未纳入。gcc-15 上，调整旧推导和特性宏预期后，L1F3 有 4 项、L2F3 有 6 项通过，这些重试仍列为原预期失败。发布分支结果与 E3 分开统计。


## 剩余验证

- 三个目标架构分别运行 Base 和 Unified 全量 QB，均包含 llvm。当前为 UNVERIFIED。
- 用 DejaGnu 执行完整 libstdc++ make check，逐项分析发布分支失败。当前为 UNVERIFIED。

报告引用的 g3- 文件均位于 tools/bolt/results/task246/。g3-logs/ 中分别归档真实构建和其余检查的输出。g3-scripts/ 保存了生成和复核脚本。早期试排只用于辨认依赖。最终的 g3-am.json、g3-audit.tsv、g3-replay.csv 和 g3-h-comparison.json 均对应 23 / 6 / 77 版本。

## 标题对照

按 v2 的顺序列出全部邮件。单项和合并项均按本地上游对象的原始 Subject 核对，保留拼写、标点、PR 和 CVE 编号。合并项正文逐个列出来源和标题。v2 L1 0011 的主修复是 ae1c59c8de4，前置简化和测试跟进仍列在正文。署名本地的修复维持原题，包括撤销多余适配的 L1 0005。106 封邮件均保留原正文和六段说明，应用后复核作者、时间、标题及正文。

### L1

| v2 | 原标题 | → v3 | 新标题 |
| --- | --- | --- | --- |
| 0001 | `libstdc++: Keep equivalent keys together on list assignment` | l1 0001 | `libstdc++: Keep equivalent keys together on list assignment` |
| 0002 | `libstdc++: Fix C++98 uninitialized_fill with forward iterators` | l1 0002 | `libstdc++: Fix regression in std::uninitialized_fill for C++98 [PR120931]` |
| 0003 | `libstdc++: Fix std::deque::emplace calling wrong _M_insert_aux [PR90389]` | l1 0003 | `libstdc++: Fix std::deque::emplace calling wrong _M_insert_aux [PR90389]` |
| 0004 | `libstdc++: Normalize key and value types in map deduction guides` | l1 0004 | `libstdc++: Support maps deduction from_range of tuples.` |
| 0005 | `libstdc++: Preserve the including file's pedantic diagnostics` | l1 0005 | `libstdc++: Preserve the including file's pedantic diagnostics` |
| 0006 | `libstdc++: Exercise both deque range insertion paths` | l1 0006 | `libstdc++: Exercise both deque range insertion paths` |
| 0007 | `libstdc++: Guard reused nodes during unique-key list assignment` | l1 0007 | `libstdc++: Guard reused nodes during unique-key list assignment` |
| 0008 | `libstdc++: Balance diagnostic state in hashtable.h` | l1 0008 | `libstdc++: Balance diagnostic state in hashtable.h` |
| 0009 | `libstdc++: Limit container header requests to intended features` | l1 0009 | `libstdc++: Limit container header requests to intended features` |
| 0010 | `libstdc++: Allow constexpr vector construction from input ranges [PR119282]` | l1 0010 | `libstdc++: Missing 'constexpr' in vector's from_range ctor [PR119282]` |
| 0011 | `libstdc++: Give vector range construction a single storage owner [PR120367]` | l1 0011 | `libstdc++: Fix vector(from_range_t, R&&) for exceptions [PR120367]` |
| 0012 | `libstdc++: Include the algorithm declarations in the priority queue test` | l1 0012 | `libstdc++: Include missing algorithm header in priority_queue tests.` |
| 0013 | `libstdc++: Check vector<bool> lengths before rounding to words` | l1 0013 | `libstdc++: Fix overflow in std::vector<bool> constructors (CVE-2026-114691)` |
| 0014 | `libstdc++: Convert range distances for multi-key rehash [PR119358]` | l1 0014 | `libstdc++: Cast difference_type for insert_range unordered non-unique containers [PR119358]` |
| 0015 | `libstdc++: Forward bit-vector emplacement arguments` | l1 0015 | `libstdc++: Fix std::vector<bool>::emplace to forward parameter` |
| 0016 | `libstdc++: Return the first inserted vector element` | l1 0016 | `libstdc++: Fix return value of vector::insert_range` |
| 0017 | `libstdc++: Skip empty vector insertions [PR121313]` | l1 0017 | `libstdc++: Fix-self element self-assigments when inserting an empty range [PR121313]` |
| 0018 | `libstdc++: Keep overlapping append sources valid until copied` | l1 0018 | `libstdc++: Fix std::vector::append_range for overlapping ranges` |
| 0019 | `libstdc++: Restrict the pair optimization to map keys [PR117686]` | l1 0019 | `libstdc++: Fix std::unordered_set::emplace optimization [PR117686]` |
| 0020 | `libstdc++: Constrain range deduction for vector and deque` | l1 0020 | `libstdc++: Add missing constraints to vector and deque deduction guides` |
| 0021 | `libstdc++: Skip empty deque range insertion [PR118035]` | l1-opt 0001 | `libstdc++: Fix std::deque::insert(pos, first, last) undefined behaviour [PR118035]` |
| 0022 | `libstdc++: Destroy uninitialized arrays correctly in C++17 [PR120397]` | l1 0021 | `libstdc++: Fix std::uninitialized_value_construct for arrays [PR120397]` |
| 0023 | `libstdc++: Complete allocator-aware unordered constructors` | l1 0022 | `libstdc++: Implement missing allocator-aware constructors for unordered containers.` |
| 0024 | `libstdc++: Optimize __uninitialized_copy_a for std::deque iterators [PR124463]` | l1-opt 0002 | `libstdc++: Optimize __uninitialized_copy_a for std::deque iterators [PR124463]` |
| 0025 | `libstdc++: Fix std::forward_list::assign assignable check [PR122661]` | l1-opt 0003 | `libstdc++: Fix std::forward_list::assign assignable check [PR122661]` |
| 0026 | `libstdc++: Initialize all members of hashtable local iterators` | l1-opt 0004 | `libstdc++: Initialize all members of hashtable local iterators` |
| 0027 | `libstdc++: [_Hashtable] Fix hash code cache usage when stateful hash functor` | l1-opt 0005 | `libstdc++: [_Hashtable] Fix hash code cache usage when stateful hash functor` |
| 0028 | `libstdc++: Suppress -Wclass-memaccess warnings in bits/stl_uninitialized.h` | l1 0023 | `libstdc++: Suppress -Wclass-memaccess warnings in bits/stl_uninitialized.h` |
| 0029 | `libstdc++: store the length after the store of the null character` | l1-opt 0006 | `libstdc++: store the length after the store of the null character` |

### L2

| v2 | 原标题 | → v3 | 新标题 |
| --- | --- | --- | --- |
| 0001 | `libstdc++: Implement C++23 <flat_map> (P0429R9)` | l2 0001 | `libstdc++: Implement C++23 <flat_map> (P0429R9)` |
| 0002 | `libstdc++: Implement C++23 <flat_set> (P1222R4)` | l2 0002 | `libstdc++: Implement C++23 <flat_set> (P1222R4)` |
| 0003 | `libstdc++: Fix flat_foo::insert_range for non-common ranges [PR118156]` | l2 0003 | `libstdc++: Fix flat_foo::insert_range for non-common ranges [PR118156]` |
| 0004 | `libstdc++: Support maps deduction from_range of tuples.` | l2 0004 | `libstdc++: Support maps deduction from_range of tuples.` |
| 0005 | `libstdc++: Fix handling of common cpp20-only ranges for flat sets [PR119415]` | l2 0005 | `libstdc++: Fix handling of common cpp20-only ranges for flat sets [PR119415]` |
| 0006 | `libstdc++: Check presence of iterator_category for flat_sets insert_range [PR119415]` | l2 0006 | `libstdc++: Check presence of iterator_category for flat_sets insert_range [PR119415]` |
| 0007 | `libstdc++: Avoid redundant value_type object in flat_set::emplace [PR119620]` | l2 0007 | `libstdc++: Avoid redundant value_type object in flat_set::emplace [PR119620]` |
| 0008 | `libstdc++: Increase timeouts for format and flat_maps tests` | l2 0008 | `libstdc++: Increase timeouts for format and flat_maps tests` |
| 0009 | `libstdc++: Strip reference and cv-qual in range deduction guides for maps.` | l2 0009 | `libstdc++: Strip reference and cv-qual in range deduction guides for maps.` |
| 0010 | `libstdc++: Fix availability of std::erase_if(std::flat_foo) [PR119427]` | l2 0010 | `libstdc++: Fix availability of std::erase_if(std::flat_foo) [PR119427]` |
| 0011 | `libstdc++: Fix tuple/pair confusion with std::erase_if(flat_map) [PR120465]` | l2 0011 | `libstdc++: Fix tuple/pair confusion with std::erase_if(flat_map) [PR120465]` |
| 0012 | `libstdc++: Compare keys and values separately in flat_map::operator==` | l2 0012 | `libstdc++: Compare keys and values separately in flat_map::operator==` |
| 0013 | `libstdc++: Fix flat_map::operator[] for const lvalue keys [PR120432]` | l2 0013 | `libstdc++: Fix flat_map::operator[] for const lvalue keys [PR120432]` |
| 0014 | `libstdc++: Inconsistent const in flat_map's value_type [PR122921]` | l2 0014 | `libstdc++: Inconsistent const in flat_map's value_type [PR122921]` |
| 0015 | `libstdc++: Fix incorrect move in flat_map::_M_try_emplace [PR125374]` | l2 0015 | `libstdc++: Fix incorrect move in flat_map::_M_try_emplace [PR125374]` |
| 0016 | `libstdc++: Fix suboptimal complexity of flat_map::_M_insert` | l2 0016 | `libstdc++: Fix suboptimal complexity of flat_map::_M_insert` |
| 0017 | `libstdc++: Optimize flat_map range insertion for pair-like elements` | l2 0017 | `libstdc++: Optimize flat_map range insertion for pair-like elements` |
| 0018 | `libstdc++: Add header mdspan to the build-system.` | l2 0018 | `libstdc++: Add header mdspan to the build-system.` |
| 0019 | `libstdc++: Implement std::extents [PR107761].` | l2 0019 | `libstdc++: Implement std::extents [PR107761].` |
| 0020 | `libstdc++: Add tests for std::extents.` | l2 0020 | `libstdc++: Add tests for std::extents.` |
| 0021 | `libstdc++: Fix class mandate for extents.` | l2 0021 | `libstdc++: Fix class mandate for extents.` |
| 0022 | `libstdc++: Fix bug in default ctor of extents.` | l2 0022 | `libstdc++: Fix bug in default ctor of extents.` |
| 0023 | `libstdc++: Improve naming, whitespace and silence warnings for extents.` | l2 0023 | `libstdc++: Improve naming, whitespace and silence warnings for extents.` |
| 0024 | `libstdc++: Implement layout_left from mdspan.` | l2 0024 | `libstdc++: Implement layout_left from mdspan.` |
| 0025 | `libstdc++: Add tests for layout_left.` | l2 0025 | `libstdc++: Add tests for layout_left.` |
| 0026 | `libstdc++: Implement layout_right from mdspan.` | l2 0026 | `libstdc++: Implement layout_right from mdspan.` |
| 0027 | `libstdc++: Add tests for layout_right.` | l2 0027 | `libstdc++: Add tests for layout_right.` |
| 0028 | `libstdc++: Implement layout_stride from mdspan.` | l2 0028 | `libstdc++: Implement layout_stride from mdspan.` |
| 0029 | `libstdc++: Add tests for layout_stride.` | l2 0029 | `libstdc++: Add tests for layout_stride.` |
| 0030 | `libstdc++: Make layout_left(layout_stride) noexcept.` | l2 0030 | `libstdc++: Make layout_left(layout_stride) noexcept.` |
| 0031 | `libstdc++: Uglify __mapping_alike template parameter and fix test and typo in comment.` | l2 0031 | `libstdc++: Uglify __mapping_alike template parameter and fix test and typo in comment.` |
| 0032 | `libstdc++: Implement default_accessor from mdspan.` | l2 0032 | `libstdc++: Implement default_accessor from mdspan.` |
| 0033 | `libstdc++: Use template keyword in __mapping_of alias template` | l2 0033 | `libstdc++: Use template keyword in __mapping_of alias template` |
| 0034 | `libstdc++: Check prerequisites of layout_*::operator().` | l2 0034 | `libstdc++: Check prerequisites of layout_*::operator().` |
| 0035 | `libstdc++: Check prerequisite of extents::extents.` | l2 0035 | `libstdc++: Check prerequisite of extents::extents.` |
| 0036 | `libstdc++: Restructure mdspan tests to reuse IntLike.` | l2 0036 | `libstdc++: Restructure mdspan tests to reuse IntLike.` |
| 0037 | `libstdc++: Implement __mdspan::__size.` | l2 0037 | `libstdc++: Implement __mdspan::__size.` |
| 0038 | `libstdc++: Implement mdspan and tests [PR107761].` | l2 0038 | `libstdc++: Implement mdspan and tests [PR107761].` |
| 0039 | `libstdc++: Set feature test macro for complete C++23 mdspan [PR107761].` | l2 0039 | `libstdc++: Set feature test macro for complete C++23 mdspan [PR107761].` |
| 0040 | `libstdc++: Validate user-provided stride values for layout_stride.` | l2 0040 | `libstdc++: Validate user-provided stride values for layout_stride.` |
| 0041 | `libstdc++: Assert that produced layout_stride::mapping is unique.` | l2 0041 | `libstdc++: Assert that produced layout_stride::mapping is unique.` |
| 0042 | `libstdc++: Correct implementation of uniqueness check for layout_stride::mapping.` | l2 0042 | `libstdc++: Correct implementation of uniqueness check for layout_stride::mapping.` |
| 0043 | `libstdc++: fix element construction in std::deque::emplace [PR118087]` | l2 0043 | `libstdc++: fix element construction in std::deque::emplace [PR118087]` |
| 0044 | `libstdc++: Directly implement ranges::heap algos [PR100795]` | l2 0044 | `libstdc++: Directly implement ranges::heap algos [PR100795]` |
| 0045 | `libstdc++: Make __max_size_type and __max_diff_type structural` | l2 0045 | `libstdc++: Make __max_size_type and __max_diff_type structural` |
| 0046 | `libstdc++: Directly implement ranges::sort [PR100795]` | l2 0046 | `libstdc++: Directly implement ranges::sort [PR100795]` |
| 0047 | `libstdc++: Directly implement ranges::inplace_merge [PR100795]` | l2 0047 | `libstdc++: Directly implement ranges::inplace_merge [PR100795]` |
| 0048 | `libstdc++: Directly implement ranges::stable_sort [PR100795]` | l2 0048 | `libstdc++: Directly implement ranges::stable_sort [PR100795]` |
| 0049 | `libstdc++: Directly implement ranges::stable_partition [PR100795]` | l2 0049 | `libstdc++: Directly implement ranges::stable_partition [PR100795]` |
| 0050 | `libstdc++: Directly implement ranges::nth_element [PR100795]` | l2 0050 | `libstdc++: Directly implement ranges::nth_element [PR100795]` |
| 0051 | `libstdc++: Directly implement ranges::sample [PR100795]` | l2 0051 | `libstdc++: Directly implement ranges::sample [PR100795]` |
| 0052 | `libstdc++: Directly implement ranges::shuffle [PR100795]` | l2 0052 | `libstdc++: Directly implement ranges::shuffle [PR100795]` |
| 0053 | `libstdc++: do not use an unreserved name in _Temporary_buffer [PR119496]` | l2 0053 | `libstdc++: do not use an unreserved name in _Temporary_buffer [PR119496]` |
| 0054 | `libstdc++: Simplify nullary _Flat_set_impl::_M_try_emplace overload` | l2 0054 | `libstdc++: Simplify nullary _Flat_set_impl::_M_try_emplace overload` |
| 0055 | `libstdc++: Retain the GNU temporary_buffer size query` | l2 0055 | `libstdc++: Retain the GNU temporary_buffer size query` |
| 0056 | `libstdc++: Respect iterator difference types in ranges algorithms [PR121890]` | l2 0056 | `libstdc++: Fix algorithms to use iterators' difference_type for arithmetic [PR121890]` |
| 0057 | `libstdc++: Handle null buffers in ranges::stable_sort [PR123180]` | l2 0057 | `libstdc++: Fix ranges::stable_sort handling of null buffer [PR123180]` |
| 0058 | `libstdc++: Support unsized sentinels in ranges::shuffle [PR121917]` | l2 0058 | `libstdc++: Fix ranges::shuffle for non-sized range [PR121917]` |
| 0059 | `libstdc++: Accept generators without result_type [PR121919]` | l2 0059 | `libstdc++: Do not assume URBG::result_type exists [PR121919]` |
| 0060 | `libstdc++: Respect iter_move in ranges algorithms [PR105609, PR120789]` | l2 0060 | `libstdc++: Fix ranges::move and ranges::move_backward to use iter_move [PR105609]` |
| 0061 | `libstdc++: Seed temporary storage from move-only proxy ranges` | l2 0061 | `libstdc++: Seed temporary storage from move-only proxy ranges` |
| 0062 | `libstdc++: Use iter_move when compacting a range [PR120789]` | l2 0062 | `libstdc++: Use ranges::iter_move in ranges::remove_if [PR120789]` |
| 0063 | `libstdc++: Materialize rotated values with iter_move [PR121913]` | l2 0063 | `libstdc++: ranges::rotate should use ranges::iter_move [PR121913]` |
| 0064 | `libstdc++: Preserve index value categories in mdspan [PR121061]` | l2 0064 | `libstdc++: Fix constraint for custom integer types in mdspan [PR121061]` |
| 0065 | `libstdc++: Allow character stride types in layout_stride` | l2 0065 | `libstdc++: Allow character stride types in layout_stride` |
| 0066 | `libstdc++: Propagate exception guarantees through mdspan` | l2 0066 | `libstdc++: Strengthen exception guarantee for mdspan methods.` |
| 0067 | `libstdc++: Deduce mdspan from a handle passed by value` | l2 0067 | `libstdc++: Accept data_handle_type by value in mdspan deduction guide.` |
| 0068 | `libstdc++: Respect rank-zero extent conversions in mdspan` | l2 0068 | `libstdc++: Convertibility of rank == 0 layouts, LWG4272.` |
| 0069 | `libstdc++: Apply P3567R2 and restore flat list assignment` | l2 0069 | `libstdc++: Implement P3567R2 flat_meow fixes` |
| 0070 | `libstdc++: fix a dangling reference crash in ranges::is_permutation [PR118160]` | l2 0070 | `libstdc++: fix a dangling reference crash in ranges::is_permutation [PR118160]` |
| 0071 | `libstdc++: Fix concept checks for std::unique_copy [PR120384]` | l2 0071 | `libstdc++: Fix concept checks for std::unique_copy [PR120384]` |
| 0072 | `libstdc++: Implement LWG 2439 for std::unique_copy [PR120386]` | l2 0072 | `libstdc++: Implement LWG 2439 for std::unique_copy [PR120386]` |
| 0073 | `libstdc++/ranges: Fix more wrong value type init from reference type [PR111861]` | l2 0073 | `libstdc++/ranges: Fix more wrong value type init from reference type [PR111861]` |
| 0074 | `libstdc++: Don't dereference past-the-end iterator with overloaded operator&& [PR125981]` | l2 0074 | `libstdc++: Don't dereference past-the-end iterator with overloaded operator&& [PR125981]` |
| 0075 | `libstdc++: Better CTAD for span and mdspan [PR120914].` | l2 0075 | `libstdc++: Better CTAD for span and mdspan [PR120914].` |
| 0076 | `libstdc++: Add more template keywords to <mdspan> for Clang` | l2 0076 | `libstdc++: Add more template keywords to <mdspan> for Clang` |
| 0077 | `libstdc++: Silence warning in mdspan.` | l2 0077 | `libstdc++: Silence warning in mdspan.` |

