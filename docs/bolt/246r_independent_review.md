# 246r 独立审查与质量验证

**建议修正后再把 S1F 列为完整通过。** S0 的五个目标复现均已修复。另有三个需要补齐的 S1F 编译场景，涉及代理迭代器的移动、无序 map 的分配器构造函数和字符类型的 stride。S0F 也保留了唯一键赋值的异常泄漏。没有发现必须撤回五个修复的 Blocker。

在 46 项变更相关正向用例中，按原指令应当编译通过的有 3 项失败。另有 2 项 vector 用例原来只要求编译，手动运行后断言失败。临时副本修改头和夹具后 **35 项运行、11 项仅编译全部通过**。额外的 ASan、CTAD、独立头及负例单列，不计入 46 项。

[证据与复现步骤](../../tools/bolt/results/task246/r-codex/README.md) · [建议 diff](../../tools/bolt/results/task246/r-codex/proposals.diff) · [原树测试](../../tools/bolt/results/task246/r-codex/suite.log) · [修法复测](../../tools/bolt/results/task246/r-codex/candidate-suite.log) · [汇总](../../tools/bolt/results/task246/r-codex/summary.log)

## 范围与方法

先检查邮件补丁、完整源树和上游提交，再运行独立用例并写下 [初判](../../tools/bolt/results/task246/r-codex/independent.txt)，随后才对照 246 报告和既有证据。用 `identity.py` 核对了 5+59 个补丁的源码 diff。S0 为 0d24f8c06，S0F 为 ad71fe4e5，原 S1 为 b734d4dda，S1F 为 070dbf86f。下文代码行号默认基于 S1F 的 libstdc++-v3/include，测试相对 libstdc++-v3/testsuite。表内命令按复现入口设置 R、工作目录及优先级。日志中 base / s0 / s1 / cand 分别代表 S0、S0F、S1F 和建议修法副本。

Tizen x86_64 GCC 14.2.0，使用源码覆盖安装头和现成运行库。ASan 开启泄漏检测。单项最多三个编译并发，总并发不超过四。未写 fix 分支、补丁目录或 245 队列。建议 diff 在完整 S1F 上通过 `git apply --check`。

## 发现表

| ID | 严重度 | 位置 | 问题 | 证据（命令和输出） | 建议修法 | 置信度 |
|---|---|---|---|---|---|---|
| R1 | Major | bits/ranges_algobase.h:272,285,412,428，bits/ranges_algo.h:1138,2042，bits/stl_tempbuf.h:212–219，std/flat_map:562–574 | #46 新增的 sort/118209.cc 仍失败。zip 解引用得到引用 tuple，移动这个 tuple 不等于移动所指对象。还会使新 flat_map 的 insert_range 拒绝只可移动的 mapped_type。S0 的 zip 排序本已失败，S1F 失败位置变了。 | `bash $R/verify.sh`，verify.log:14–51,116–156,807–852。排序报 deleted tuple assignment，flat.cc -DMOVEONLY 也失败。cand:1160–1161,1176–1177 均 rc=0。 | 在 ranges 的 move、move_backward、unique 中用 iter_move，临时缓冲区也要正确移动 seed。见 diff。样例只在旧构造不成立时切换 seed，正式回移应优先隔离 ranges 语义，复测有自定义 iter_move 且两种构造均合法的代理、非等长哨兵和经典算法。 | 高 |
| R2 | Major | bits/unordered_map.h:254–266,1249,1500–1512,2262，23_containers/{unordered_map,unordered_multimap}/cons/deduction.cc:212,221 | #9 的新测试在 C++17 和 20 都失败。类型能推导，缺少的是 (first,last,alloc) 构造。基线有相应 guide，S0 #4 只改别名，不能补出构造函数。 | `bash $R/verify.sh`，verify.log:157–800 四次 no matching function，1162–1169 四次 rc=0。 | 按 GCC 16 LWG 2713 补两个委托构造，传 0、默认 hasher 和 key_equal。增加非默认分配器、与桶数重载的消歧测试，保留原静态断言。 | 高 |
| R3 | Major | std/mdspan:53–83,213–215,918–929，std/utility:149–150 | #58 对 unsigned char 索引和合法的 char16_t 或 wchar_t 步长 {3,1} 拒编。两值可表示，源类型上限更宽时进入 cmp_less_equal，其不接受这些字符类型。该问题也存在于所取上游 helper。 | `bash $R/extra.sh` 和 `bash $R/verify.sh`，verify.log:1117–1150。int 步长成功，两个字符类型均 static assertion failed。cand:1182–1187 全通过。 | 仅在整型分支比较时对源做一元 + 整型提升，保留上界和负数断言。复测普通、debug、超界及自定义转换。不应把所有宽源都先转为窄目标。 | 高 |
| R4 | Major | bits/hashtable.h:625–636,2372–2395 | 唯一键路径原有泄漏。空 unordered_set 执行 t={42}，节点分配成功后 13 桶分配抛 bad_alloc，直接传入的节点无守卫。多键路径已修好。 | `bash $R/rehash.sh`，rehash.log:45–108。S0F/S1F MULTI outstanding=0，UNIQUE outstanding=1，ASan 各报 16 字节。cand 两者均 0。 | 在查重之后也给 unique 路径套 _Scoped_node，插入成功才清空指针。不要在查重前构造。保留两种容器的故障注入。 | 高 |
| R5 | Minor | bits/hashtable.h:961,983,1084 | 既有多余 pop 会弹掉调用者的诊断设置，影响包含 unordered_map 的用户代码。与 ranges_base.h 的 push 泄漏是两处独立问题。 | `python3 $R/scan.py` 得 MISSING 1084。`bash $R/verify.sh`，diag.cc 设置 unused-variable 为 error，原树 rc=0，cand:1153–1159 正确报错。 | 删除 983 的提前 pop，让 961 到 1084 覆盖两段 if constexpr。测试包含前后的用户诊断，兼顾 C++11/14。 | 高 |
| R6 | Minor | bits/ranges_base.h:74–79,393 | #5 恢复用户诊断，同时在指定警告组合下暴露本头 5 条 __int128 警告，另有后续头原被压住的警告。不能声称零新增。 | `python3 $R/headers.py`，headers.tsv:399,402,456，C++23 flat_map 8→13、flat_set 7→12、mdspan 5→10。extra.log:219–232 逐条定位。 | 仅包围两个扩展重载做成对 push/pop，转换表达式使用 __extension__。verify.log:1188–1267 三模式保留用户警告，本头五条消失。不要恢复覆盖其余头的全局抑制。 | 高 |
| R7 | Minor | experimental/socket:469,794,1883,1991 | 既有 basic_socket_acceptor::close(error_code&) 调用基类不存在的 _close。 | `bash $R/verify.sh`，verify.log:1–11,52–62,103–113 的 tcp::acceptor 都报 _close is not a member。cand:1151–1152 rc=0。 | 与 basic_socket 一样调用 __base::close(__ec)，另提既有问题修补。增加显式实例化和未打开 acceptor 的关闭测试。未运行网络操作。 | 高 |
| R8 | Minor | 23_containers/vector/{,bool/}modifiers/insert/insert_range.cc:1,36–37/32–33,106/102；e-review-stage1-verdicts.tsv:56 | #55 的返回值修复成立，原表“both range tests run”没有对应证据。两文件只要求 compile，前面插入前五项却与后五项比较，且 constexpr 内只引用函数名。 | `python3 $R/suite.py`，suite.log:61–68 两次 rc=134。`bash $R/verify.sh`，verify.log:1268–1271 修正后两次 rc=0。 | 改为 dg-do run，输入改成 [a+4,a+9)，在 constexpr 中真正调用 do_test。保留 #55 修过的 [a+1,a+4)。运行成本略增。 | 高 |
| R9 | Minor | bits/stl_iterator.h:2988–3008，bits/stl_map.h:128,1509–1532 | #4 与 GCC 16 一致，但旧代码存在源兼容性和语义变化。显式旧 allocator 可能拒编，mapped 引用也可能静默变为副本。 | `bash $R/live.sh`、`bash $R/extra.sh`。live.log 中改源值后 7→2，extra.log:10–11,42–49 表明严格 C++17 旧 allocator 从通过变为 static assertion failed，20 同。 | 保留缺陷修正，发布说明明确 CTAD 迁移。需要旧引用语义时显式指定 map 类型，需要值语义时同步更新 allocator 的 value_type。增加引用别名和显式 allocator 回归。 | 高 |
| R10 | Nit | std/mdspan:1151–1169，#41 | 受 __glibcxx_submdspan 保护的残段在本树没有 __suboffset、__subextents、__substrides 等实现。当前不激活，日后单开宏会失败。 | `python3 $R/scan.py` 的 members.tsv 末段及 `rg -n -e __glibcxx_submdspan -e __suboffset -e __subextents -e __substrides data/e/fix-s1/libstdc++-v3/include` 仅命中这一段。 | 当前可接受。删除孤立块或把它与完整 submdspan 依赖一起回移，打开宏时必须单独实例化。 | 高 |

## 确认正确的项

### S0 五个补丁与逐点测试

[point.log](../../tools/bolt/results/task246/r-codex/point.log) 用每个补丁落下时的累计头文件，逐点执行 10 项检查。[run.log](../../tools/bolt/results/task246/r-codex/run.log) 的 S0F 和 S1F 两组各 8 项均通过，包含普通和 _GLIBCXX_DEBUG 两种构建。base 负对照分别复现多键分组、C++98 声明查找和 C++23 deque 两条路径的错误。

1. **多键赋值。** bits/hashtable.h:591–641 先把旧链移交给 __roan，再清桶。按输入数量预估，只在需要时扩桶。初始单桶可能跳过预扩容，2403–2449 仍在插入前调用 _M_need_rehash，必要时以 false_type 重排多键组。之后存码并按当前桶数重新算桶。空 hint 走 2135–2154 的查找，找到就插到第一个等价节点前，否则插到桶首。旧等价组的内部相对次序保持，新值可以排在组首，不能据此承诺迭代顺序与输入一致。2450 前存在的 hint 后继比较不会在空 hint 路径执行。
   - bits/hashtable_policy.h:206–231 的复用池持有未消费链，取出后先断链，重构失败由 _NodePtrGuard 释放。哈希先于取节点。取出成功至挂链前，bits/hashtable.h:300–317,634–636 的 _Scoped_node 覆盖扩桶和比较抛出，插入后才移交所有权。抛出时验证已插入前缀和容器可再次赋值，不要求回滚至旧内容。
   - hash.cc 覆盖空池、部分复用、剩余池，缓存及非缓存 hash，状态不同的两个分配器，POCCA/POCMA 四组合和实际复制、移动赋值。每轮 792 次初始化列表赋值，捕获 336 次预期异常，剩余分配为 0。cache.log 在 13 桶碰撞后改为 97 桶，6 个新码均重算，rehash 没有额外调用可抛 hash。节点提取和 merge 也通过。另见 R4。
2. **C++98。** bits/stl_uninitialized.h:59–65 在依赖名查找前引入通用 __niter_base。330–371,431–435 仅字节目标加整数源走 true 分派，裸指针走 memset，可展开包装器递归到指针，其余前向迭代器走 __do_uninit_fill。false 分派也走 fill。copy 的 172,194 仍走 copy。
   - deque.tcc:315,331 前后插入直接进入 fill_a，stl_deque.h:1391,2074 的扩长 resize/assign 由此到达。deque.tcc:734,773 的中插组合经 stl_uninitialized.h:778,804，构造时 402,404 是分段裸指针。fill.cc 分别验证前、后、中插两侧、跨段构造及扩长。
   - stl_uninitialized.h:465–494,556–562 的 fill_n 是另一套分派。可展开时先计算末端再调用 true::fill，普通前向迭代器走 __do_uninit_fill_n。stl_vector.h:1898、vector.tcc:287,686,715 的构造、赋值、带或不带扩容的插入和 resize，以及 ext/ropeimpl.h:1557,1577 的字节缓冲区主要走指针路径。不能把它们全计为 356 行命中。共享指针数组和并行执行策略接口不属于 C++98。
   - fill.cc 直接测试 It、裸指针和 normal_iterator 两种 API。legacy.cc 另外对非平凡元素的 copy/fill/fill_n 注入构造异常，验证销毁计数，覆盖 string、list、slist、vector<bool>、树容器和多键树。legacy.log 普通及 debug 均通过。
3. **deque。** S0F bits/deque.tcc:230 是单元素 const&，344 是计数，654 和 930 是四参范围。662,668,702,788 为对应定义或语言分支。stl_deque.h:1724 的右值 insert 转到 emplace，deque.tcc:203 和输入范围的 940 直接走 _M_emplace_aux，无法落入新 const&。S1F #44 进一步用 allocator 构造 _Temporary_value。C++11/23 中间右值插入和 emplace 一共 0 拷贝、7 移动，unique_ptr、容器内别名、前向及流式范围均通过。S0 原 C++11 对照也是 0/7。未见移动退化。
4. **map 迭代器对。** 下表两种标准结果相同，见 live.log、extra.log 和 identity.log。旧规则是仅去 key 顶层 const，mapped 原样；新规则两侧各自 remove_cvref。stl_iterator.h:2988 起 21 行与上游 gcc16 的 5b20e84da84 完全相同，stl_map.h:1509–1532 的 guide 与上游均使用这些别名。上游栏是源码推导。

| 输入 value_type | S0 推导的 K、V | S0F / S1F / GCC 16 规则 |
|---|---|---|
| pair<const K,V> | K, V | K, V |
| pair<const K,const V> | K, const V | K, V |
| pair<K,V&> | K, V&，跟随原对象 | K, V，持有副本 |
| pair<K&,V&> 或 pair<const K&,const V&> | 保留两侧引用和被引用类型的限定，实例化 map 可能发生引用折叠重载冲突 | K, V |
| pair<K&&,V&&> | K&&, V&&，同样有重载冲突风险 | K, V |
| pair<volatile K, volatile V> | volatile K, volatile V | K, V |
| tuple<K,V> | 无匹配推导 | 仍无匹配推导，C++17/20 不启用 tuple-like 分支 |

比较器、默认分配器随别名更新。显式分配器保持原类型，见 R9。表中别名可推导不保证所有元素可构造。C++23 的 from_range 另测四种 map 的用例和 from_range_cvref.cc。没有把初始化列表 guide 算作迭代器 guide。

5. **诊断范围。** 未发现 _GLIBCXX26_RANGE_ALGO_DEF_VAL_T 消费点。point.log 的三次用户代码警告均出现。headers.py 每个 TU 只包含一个头，使用 -Wall -Wextra -Wpedantic -Wsystem-headers 和 -std=c++20/23/26。S0F 每模式 96 个，S1F 每模式 99 个再加 199 个扩展或间接头。前后共 1,182 对，2,364 次语法检查，没有新增错误或退出状态变化。178 对两侧都不能单独编译，其中主表为 bits/stl_bvector.h、bits/vector.tcc、bits/deque.tcc、bits/ranges_algo.h，另外 154 对详见 extra-headers.tsv 的 rc 列。不能把这些记为成功。
   - S0F 在两侧都成功的 276 对中有 168 对新增警告。S1F 的 728 对中有 600 对新增警告。除本头外，format、limits、charconv、bits/regex_automaton.h 和 bits/ranges_util.h 等既有代码也重新受到检查。三个 stage1 新头在三种模式下都成功，明细见 summary.log。对 R6 的临时修法只复测了直接头和调用方，未做全闭包零警告承诺。

### S1F 同类问题排查

[scan.log](../../tools/bolt/results/task246/r-codex/scan.log) 记录了 854 个文件。遍历 include 下源码，排除 Makefile.am、Makefile.in、version.def。行号保留，先去掉注释再列候选。

- **唯一键入口**。unique.tsv 9 处中 hashtable.h:914,2372 是声明与定义。630 在 unique 守卫内，1038 来自 map 的 try_emplace，1153 与 1275 是唯一键节点回插与 merge，2271 是 _M_emplace_uniq。hashtable_policy.h:850,877 属于 782 的 true 特化。unordered_map.h:1841,1846,1942,1956 和 unordered_set.h:1522,1527,1627,1641 中多键回插、合并均用 multi 入口。未发现另一处多键误用。
- **C++98**。legacy.tsv 收录 583 个条件分支词法命中，family.tsv 收录 638 个复制、填充等相关命中，含宏、声明和通用实现。按上文 2 的调用链核对逐个 uninit 分派，尤其是 490 将计数转换为首尾迭代器后调用 fill，这是合理调用。未发现另一处 copy/fill 互换。
- **诊断栈**。diag.tsv 按文件与嵌套层级记录 86 对和 1 个无配对 pop。唯一命中已实际验证，见 R5。
- **基类及辅助成员**。members.tsv 共 8,682 处候选，首个同名 token 只用于定位。17 处未找到内部名称的逐类处置如下。ext/rope:1688,1696,1704,1881 和 ext/ropeimpl.h:343,378,387,395,404,1556,1574,1630,1653 共 13 处由 ext/rope:587–591,1525–1529 的 token 拼接产生，crope 运行通过。experimental/socket 一处为 R7，std/mdspan 三处为 R10。另查 vector.tcc:1027,1073 对应 stl_vector.h:418,429，flat 两套实现别名及零参 emplace 通过实例化，deque 见上文。不能由同名匹配推定所有依赖名可用。

## S1 的 19 个 DIFFERENT-OK 逐项裁决

[原序列](../../tools/bolt/results/task246/r-codex/original.tsv) 复算为 40 个增删行一致，17 个部分差异和 2 个本地适配，编号与 e-review-stage1-verdicts.tsv 一致。[重排后](../../tools/bolt/results/task246/r-codex/ports.tsv) 是 39、18、2。多出的 #43 的实现已放入 S0 #3，S1F #43 仅留下独立 PR90389 测试。编号及上游短提交逐行见两份 TSV。对整数、字符和代理迭代器的结果优先于文本相等。

| 编号 | 裁决 | 独立核查 |
|---|---|---|
| 1 | 有条件接受 | bits/alloc_traits.h:864 已有 __not_allocator_like。省略模块导出对当前头模式可接受。flat_map 和 flat_multimap 主测试通过，但附加的 move-only 组合见 R1。 |
| 2 | 接受当前范围 | flat_set、flat_multiset 主测试通过。只缺模块导出。 |
| 4 | 接受 | ranges_base.h:42–44,1084–1094 已有 tuple 支持，重排后四个普通 map 测试在 S0 #4。两份 flat map 测试保留。 |
| 8 | 接受 | 省去三个 std/format/ranges 的 dg-timeout-factor 变更，只影响测试超时，不影响库代码。 |
| 9 | 需补齐 | 归一化表达式正确。重排后的实现已在 S0，两份无序容器新增编译测试暴露 R2，运行型 flat 测试不能覆盖。 |
| 15 | 接受当前范围 | header 与上游一致。flat_map/1.cc:278,306 的 test10 实际运行，未承诺 C++26 constexpr。建议直接包含 string，免依赖间接包含。 |
| 17 | 接受优化本身 | std/flat_map:544–561 对 pair-like 逐元素直接构造。verify.log:801–806 中预留两侧容量时 6 次移动，未预留时 12 次。这里使用 sorted_unique 迭代器入口，无法据此声称原上游带标签的 insert_range 夹具原样通过。R1 另修。 |
| 19 | 接受当前范围 | 只缺 extents 模块导出，extents 构造、转换和 custom_integer 用例通过。 |
| 24 | 接受当前范围 | 只缺 layout_left 模块导出，layouts/ctors.cc 和 mapping.cc 通过。 |
| 26 | 接受当前范围 | 只缺 layout_right 模块导出，layouts/ctors.cc 和 mapping.cc 通过。 |
| 28 | 接受当前范围 | layout_stride 导出未引入。stride.cc 主路径通过，另看 #58。 |
| 32 | 接受当前范围 | default_accessor 导出未引入。accessors/default.cc 通过。 |
| 38 | 接受当前范围 | mdspan 导出未引入。mdspan/mdspan.cc 通过。 |
| 39 | 接受 | 本地直接新建 FTM 项，version.def:984 与 version.h:1101–1109 一致，C++23 起 202207L，mdspan/version.cc 通过。 |
| 41 | 有条件接受 | std/mdspan:1060–1149 的 _S_strides_t 与成员声明一致，普通及 debug 的三维映射通过。禁用分支见 R10。 |
| 55 | 代码接受，验证需修 | vector.tcc:984–991 等实现相同。两处原测试的终点更正合理，仍需 R8 才能执行新增断言。 |
| 57 | 接受 | std/flat_set:413–414 实际调用非模板零参 helper，alg.cc 覆盖 set 和 multiset，普通和 debug 均通过。 |
| 58 | 需补齐 | 比较 0bcb57a2294 中的 31 行 helper 正文相同，早先 8c71d18f540 是来源，不能替代调用点版本。926 的调用已能解析，但 R3 表明合法整型输入覆盖不全。 |
| 59 | 接受 | stl_tempbuf.h:164 已改名。stl_algo.h:1544,2506,4950 和 ranges_algo.h:2374,3495 五处均一致。ext/memory 命中为注释。alg.cc 同时运行经典与 ranges 版 stable_partition，另跑 stable_sort。 |

**模块边界。** 在 data/gcc 执行 `git ls-tree fix/s1 libstdc++-v3/src/c++23/`，该目录只有两份 Makefile、print.cc 和 stacktrace.cc。当前没有 std.cc.in 入口，省去八项导出不影响直接包含头。将来支持语言模块或 header unit 不会自动提供具名标准模块的所有导出。引进 std 模块时应同步补齐四个 flat 容器、两组 sorted 标签对象及类型、extents、layout_left、layout_right、layout_stride、default_accessor、mdspan，并核对 dextents 等同头公开别名。在不预先包含相关头的独立 TU 中仅用 `import std;` 验证构造、索引及标签可见性，再检查 std.compat 的重导出。

## 无法验证的项与建议顺序

- 没有重建发行版 RPM 或完整 GCC，也没有运行 ARM、全量 DejaGNU、模块 BMI 或已安装上游 GCC 16 编译器。GCC 16 对照是本地上游源码级别。没有用头文件成功编译替代已发布 ABI、所有架构或运行内存认证。
- 词法扫描无法穷尽宏拼接、条件编译组合或所有模板实参。尤其是成员同名、私有继承和 C++98 的任意用户迭代器，不能根据候选清单逐项证明所有实例都成立。完整词法位置及运行验证边界已保留。未把内部头在两侧都失败的项目列为通过。
- 建议先修 R1–R3，补 R8 的可执行测试，并将 R4 的唯一键保护单独纳入异常安全修复。R5、R7 可单独报既有问题。R6 若要求严格零新增，需要对剩下的各头分别处理并重跑闭包。R9 说明迁移成本，R10 随 submdspan 的完整回移处理。以上建议均未经产品分支应用。
