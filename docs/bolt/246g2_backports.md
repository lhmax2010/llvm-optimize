# GCC 14.2 libstdc++ 维护回移 v2

## 结论

两个系列共 106 个补丁。分别从干净的 0d24f8c06f5 工作树用 git am 应用第一层及两层串联，逐提交比对树对象和作者均一致。原 stage1 为 b734d4ddaf2。E3 子集、两架构布局和符号检查通过。发布分支整组选测仍有失败，暂不作全量验收通过结论。真实构建独立记录在 246h 报告。

| 项目 | L1F | L2F |
|---|---:|---:|
| 补丁 | 29 | 77 |
| 导出增加 / 删除 | 0 / 0 | 0 / 0 |
| g-cases 及集成用例 PASS | 30 | 38 |
| 本层测试文件 PASS | 44 | 79 |
| 已有专项 PASS | 13 | 13 |
| 语言模式与混合 ASan PASS | 14 | 14 |
| 稳定排序混合链接 PASS | 8 | 8 |
| E3 PASS | 807 | 927 |
| E3 R-FAIL | 20 | 15 |
| E3 MISSING | 5 | 5 |
| E3 FAIL | 0 | 0 |

## 候选判断

g2-followups.tsv 共 62 行，其中 53 项适用，9 项不适用。等价发布分支编号并列。g2-sweep.tsv 记录从 2024 年起在三个固定分支头对相关文件执行 git log -G 的结果，g2-upstream-refs.txt 依次为 gcc-15、gcc-16、master。补扫包括 PR117686、deque 新路径未使用的变量、mdspan 依赖模板名与动态区间等。重复实现按代码核对。PR125981 仅取测试，旧比较器适配器本来就返回 bool。哈希修复限于跨表相等比较，旧 merge 已按仿函数状态判断。

第一层保留前五项的次序。0003 与 5f44b1776e7 的稳定 patch-id 相同并保留作者及 90389.cc，0006 单列范围插入。0004 在 C++17/20 也会改变迭代器推导，原 allocator 可能不再匹配，mapped 引用将推导为值。第二层移除重复 PR90389、位向量转发和插入返回值补丁。0040 把 0bcb57a2294 的调用与辅助函数合在一起，0053 同时更新 stable_partition。0061 为移动代理提供后备构造，0065 单独处理字符步长。0069 包含 P3567R2 及赋值、交换修正。

## 验证和边界

* g2-am-*.tsv、g2-series.tsv 和 g2-overlay-*.json 分别给出应用树、邮件摘要和头文件映射。测试最终采用新工作树。首次发现的 mdspan 重复测试及两个 move 测试的未定义迭代器操作已在导出前后复核，并对修订邮件重跑中间编译、回归、用例与 E3。修订只涉及三个测试文件，库头文件相同。
* 中间态按修改文件对应的公开头逐一编译，私有实现由拥有它的公开头实例化。GNU++98/11/17/20/23 合计 695 次，678 次成功，另 17 次为 C++98 引入 C++11 专有头触发的规定拒绝，R 逐项同样拒绝，见 g2-legacy-gates.tsv。若要求每条编译命令退出零，此条件未满足。
* g2-headers.tsv 用 -Wall -Wextra -Wpedantic -Wsystem-headers 在严格 C++20/23/26 直接包含受影响头及其公开入口。R 和两层各有 59 个既有失败，含依赖包含顺序的私有实现。两层相对 R 新失败均为零。g2-new-diagnostics.tsv 对同一入口及模式按文件名、级别、消息计多重集差异，逐条列出新增警告和已失败私有头内诊断变化。L1F / L2F 新警告分别为 57 / 102 次，已有失败中的额外错误诊断为 499 / 532 次，不能据此声称所有私有头独立编译通过。
* g2-symbols.json 以 R 编译器重放 47/47 个翻译单元，GNU ld 应用版本脚本。g2-layouts.json 在 x86_64 及 qemu-arm 的 armv7l 下对比 C++17/23 DWARF 的 18 项既有类型，另将 5 个新增类型与 S1 比较，16 组一致。g2-mixed-*.tsv 检查两种链接顺序及有无缓冲区。g2-added-regressions.json 的 108 项包含预期负例。
* g2-case-pairs.tsv 记录 61 次 FAIL 到 PASS 和 8 次原已通过的对照。H7 使用原来损坏的中间态，H10 另查死代码。G7、G12 直接取对应源码树测试。G13 没有单独的已交付源码或基线记录，独立复现为 UNVERIFIED。提交元数据、完整上游差异和测试存在性另查，未把原已通过项算成复现。
* R7 属于既有问题。experimental/socket 的 basic_socket_acceptor::close(error_code&) 使用 __base::_close，基类公开方法名是 close。R、L1F、L2F 均拒绝该实例化，该文件没有变动。R5 为应被拒绝的诊断保护探针。R9 显式旧分配器失败符合推导变化。R1 在第一层尚无直接 ranges 实现，第二层含移动型 flat 探针通过。
* E3 是直接编译和执行，R-FAIL 为 R 对照同样失败，MISSING 为目标前提限制。负例仅核对拒绝，DejaGnu 精确诊断 UNVERIFIED。g2-logs 下的压缩包包含原始输出，早期未完成应用时的尝试和修订前记录均不作为最终结果。

## 发布分支测试

| 分支 | 树 | 首跑 PASS | 兼容测试工具后 PASS | 仍 FAIL |
|---|---|---:|---:|---:|
| gcc15 | L1F | 39 | 39 | 10 |
| gcc15 | L2F | 41 | 41 | 8 |
| gcc16 | L2F | 23 | 149 | 38 |

g2-release-comparison.tsv 分列原始执行、替换测试工具头、适配 stdexcept_throw.h 依赖、旧层对照和更改预期后的结果。后者不计入 PASS。gcc-15 四个 map 测试仍要求 const mapped 类型，另有两个 fancy pointer 实例化不受旧链表和树支持。第一层缺四个 flat 容器，第二层两个测试要求 202207L 而 P3567R2 提供 202511L。只替换推导及宏预期的 4 / 6 项均通过。gcc-16 的新测试工具引用本树没有的 bits/stdexcept_throw.h，使用本地 util 或兼容声明重试。仍失败的项目涉及较新标准库设施、mdspan 扩展和算法；逐项归因及完整上游原样兼容性 UNVERIFIED。未将发布分支失败并入 E3 既有失败计数。

两个英文问题草稿仅保存在 g2-draft-*.md。三个架构 Base、Unified 含 llvm 的完整 QB 和完整 libstdc++ make check 均 UNVERIFIED。

## 补丁顺序

| 层 | 序号 | 标题 |
|---|---:|---|
| L1 | 0001 | libstdc++: Keep equivalent keys together on list assignment |
| L1 | 0002 | libstdc++: Fix C++98 uninitialized_fill with forward iterators |
| L1 | 0003 | libstdc++: Fix std::deque::emplace calling wrong _M_insert_aux [PR90389] |
| L1 | 0004 | libstdc++: Normalize key and value types in map deduction guides |
| L1 | 0005 | libstdc++: Preserve the including file's pedantic diagnostics |
| L1 | 0006 | libstdc++: Exercise both deque range insertion paths |
| L1 | 0007 | libstdc++: Guard reused nodes during unique-key list assignment |
| L1 | 0008 | libstdc++: Balance diagnostic state in hashtable.h |
| L1 | 0009 | libstdc++: Limit container header requests to intended features |
| L1 | 0010 | libstdc++: Allow constexpr vector construction from input ranges [PR119282] |
| L1 | 0011 | libstdc++: Give vector range construction a single storage owner [PR120367] |
| L1 | 0012 | libstdc++: Include the algorithm declarations in the priority queue test |
| L1 | 0013 | libstdc++: Check vector&lt;bool> lengths before rounding to words |
| L1 | 0014 | libstdc++: Convert range distances for multi-key rehash [PR119358] |
| L1 | 0015 | libstdc++: Forward bit-vector emplacement arguments |
| L1 | 0016 | libstdc++: Return the first inserted vector element |
| L1 | 0017 | libstdc++: Skip empty vector insertions [PR121313] |
| L1 | 0018 | libstdc++: Keep overlapping append sources valid until copied |
| L1 | 0019 | libstdc++: Restrict the pair optimization to map keys [PR117686] |
| L1 | 0020 | libstdc++: Constrain range deduction for vector and deque |
| L1 | 0021 | libstdc++: Skip empty deque range insertion [PR118035] |
| L1 | 0022 | libstdc++: Destroy uninitialized arrays correctly in C++17 [PR120397] |
| L1 | 0023 | libstdc++: Complete allocator-aware unordered constructors |
| L1 | 0024 | libstdc++: Optimize __uninitialized_copy_a for std::deque iterators [PR124463] |
| L1 | 0025 | libstdc++: Fix std::forward_list::assign assignable check [PR122661] |
| L1 | 0026 | libstdc++: Initialize all members of hashtable local iterators |
| L1 | 0027 | libstdc++: [_Hashtable] Fix hash code cache usage when stateful hash functor |
| L1 | 0028 | libstdc++: Suppress -Wclass-memaccess warnings in bits/stl_uninitialized.h |
| L1 | 0029 | libstdc++: store the length after the store of the null character |
| L2 | 0001 | libstdc++: Implement C++23 &lt;flat_map> (P0429R9) |
| L2 | 0002 | libstdc++: Implement C++23 &lt;flat_set> (P1222R4) |
| L2 | 0003 | libstdc++: Fix flat_foo::insert_range for non-common ranges [PR118156] |
| L2 | 0004 | libstdc++: Support maps deduction from_range of tuples. |
| L2 | 0005 | libstdc++: Fix handling of common cpp20-only ranges for flat sets [PR119415] |
| L2 | 0006 | libstdc++: Check presence of iterator_category for flat_sets insert_range [PR119415] |
| L2 | 0007 | libstdc++: Avoid redundant value_type object in flat_set::emplace [PR119620] |
| L2 | 0008 | libstdc++: Increase timeouts for format and flat_maps tests |
| L2 | 0009 | libstdc++: Strip reference and cv-qual in range deduction guides for maps. |
| L2 | 0010 | libstdc++: Fix availability of std::erase_if(std::flat_foo) [PR119427] |
| L2 | 0011 | libstdc++: Fix tuple/pair confusion with std::erase_if(flat_map) [PR120465] |
| L2 | 0012 | libstdc++: Compare keys and values separately in flat_map::operator== |
| L2 | 0013 | libstdc++: Fix flat_map::operator[] for const lvalue keys [PR120432] |
| L2 | 0014 | libstdc++: Inconsistent const in flat_map's value_type [PR122921] |
| L2 | 0015 | libstdc++: Fix incorrect move in flat_map::_M_try_emplace [PR125374] |
| L2 | 0016 | libstdc++: Fix suboptimal complexity of flat_map::_M_insert |
| L2 | 0017 | libstdc++: Optimize flat_map range insertion for pair-like elements |
| L2 | 0018 | libstdc++: Add header mdspan to the build-system. |
| L2 | 0019 | libstdc++: Implement std::extents [PR107761]. |
| L2 | 0020 | libstdc++: Add tests for std::extents. |
| L2 | 0021 | libstdc++: Fix class mandate for extents. |
| L2 | 0022 | libstdc++: Fix bug in default ctor of extents. |
| L2 | 0023 | libstdc++: Improve naming, whitespace and silence warnings for extents. |
| L2 | 0024 | libstdc++: Implement layout_left from mdspan. |
| L2 | 0025 | libstdc++: Add tests for layout_left. |
| L2 | 0026 | libstdc++: Implement layout_right from mdspan. |
| L2 | 0027 | libstdc++: Add tests for layout_right. |
| L2 | 0028 | libstdc++: Implement layout_stride from mdspan. |
| L2 | 0029 | libstdc++: Add tests for layout_stride. |
| L2 | 0030 | libstdc++: Make layout_left(layout_stride) noexcept. |
| L2 | 0031 | libstdc++: Uglify __mapping_alike template parameter and fix test and typo in comment. |
| L2 | 0032 | libstdc++: Implement default_accessor from mdspan. |
| L2 | 0033 | libstdc++: Use template keyword in __mapping_of alias template |
| L2 | 0034 | libstdc++: Check prerequisites of layout_*::operator(). |
| L2 | 0035 | libstdc++: Check prerequisite of extents::extents. |
| L2 | 0036 | libstdc++: Restructure mdspan tests to reuse IntLike. |
| L2 | 0037 | libstdc++: Implement __mdspan::__size. |
| L2 | 0038 | libstdc++: Implement mdspan and tests [PR107761]. |
| L2 | 0039 | libstdc++: Set feature test macro for complete C++23 mdspan [PR107761]. |
| L2 | 0040 | libstdc++: Validate user-provided stride values for layout_stride. |
| L2 | 0041 | libstdc++: Assert that produced layout_stride::mapping is unique. |
| L2 | 0042 | libstdc++: Correct implementation of uniqueness check for layout_stride::mapping. |
| L2 | 0043 | libstdc++: fix element construction in std::deque::emplace [PR118087] |
| L2 | 0044 | libstdc++: Directly implement ranges::heap algos [PR100795] |
| L2 | 0045 | libstdc++: Make __max_size_type and __max_diff_type structural |
| L2 | 0046 | libstdc++: Directly implement ranges::sort [PR100795] |
| L2 | 0047 | libstdc++: Directly implement ranges::inplace_merge [PR100795] |
| L2 | 0048 | libstdc++: Directly implement ranges::stable_sort [PR100795] |
| L2 | 0049 | libstdc++: Directly implement ranges::stable_partition [PR100795] |
| L2 | 0050 | libstdc++: Directly implement ranges::nth_element [PR100795] |
| L2 | 0051 | libstdc++: Directly implement ranges::sample [PR100795] |
| L2 | 0052 | libstdc++: Directly implement ranges::shuffle [PR100795] |
| L2 | 0053 | libstdc++: do not use an unreserved name in _Temporary_buffer [PR119496] |
| L2 | 0054 | libstdc++: Simplify nullary _Flat_set_impl::_M_try_emplace overload |
| L2 | 0055 | libstdc++: Retain the GNU temporary_buffer size query |
| L2 | 0056 | libstdc++: Respect iterator difference types in ranges algorithms [PR121890] |
| L2 | 0057 | libstdc++: Handle null buffers in ranges::stable_sort [PR123180] |
| L2 | 0058 | libstdc++: Support unsized sentinels in ranges::shuffle [PR121917] |
| L2 | 0059 | libstdc++: Accept generators without result_type [PR121919] |
| L2 | 0060 | libstdc++: Respect iter_move in ranges algorithms [PR105609, PR120789] |
| L2 | 0061 | libstdc++: Seed temporary storage from move-only proxy ranges |
| L2 | 0062 | libstdc++: Use iter_move when compacting a range [PR120789] |
| L2 | 0063 | libstdc++: Materialize rotated values with iter_move [PR121913] |
| L2 | 0064 | libstdc++: Preserve index value categories in mdspan [PR121061] |
| L2 | 0065 | libstdc++: Allow character stride types in layout_stride |
| L2 | 0066 | libstdc++: Propagate exception guarantees through mdspan |
| L2 | 0067 | libstdc++: Deduce mdspan from a handle passed by value |
| L2 | 0068 | libstdc++: Respect rank-zero extent conversions in mdspan |
| L2 | 0069 | libstdc++: Apply P3567R2 and restore flat list assignment |
| L2 | 0070 | libstdc++: fix a dangling reference crash in ranges::is_permutation [PR118160] |
| L2 | 0071 | libstdc++: Fix concept checks for std::unique_copy [PR120384] |
| L2 | 0072 | libstdc++: Implement LWG 2439 for std::unique_copy [PR120386] |
| L2 | 0073 | libstdc++/ranges: Fix more wrong value type init from reference type [PR111861] |
| L2 | 0074 | libstdc++: Don't dereference past-the-end iterator with overloaded operator&& [PR125981] |
| L2 | 0075 | libstdc++: Better CTAD for span and mdspan [PR120914]. |
| L2 | 0076 | libstdc++: Add more template keywords to &lt;mdspan> for Clang |
| L2 | 0077 | libstdc++: Silence warning in mdspan. |
