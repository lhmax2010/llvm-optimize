| ID | 级别（Blocker/Major/Minor/Nit） | 位置（补丁标题、文件、行） | 说明 | 依据（测试文件名和结果，或上游提交号） | 建议改法 | 置信度 |
|---|---|---|---|---|---|---|

## 核对一致的项

本轮未复现 L1F3 相对 S0 引入的缺陷。材料中的 22 个标题都能定位到独立提交。逐提交核对头文件与相关容器、工具测试的增删行后，22 项均有内容一致的上游提交。S0 到 L1F3 另有 1 个提交，单独列在末尾。

### 对照范围

- S0 为 `0d24f8c06f5fdd7a6b87b832dc3afacf07328fb4`，L1F3 为 `1df12c5e2019d985e7eb7f976659a538338abc8b`。两套实际使用的头文件中，差异涉及的 22 个文件均逐字节匹配各自提交。
- `releases/gcc-15` 取本地 `f4955ae16f889430cffda174140ca6a491e41c0e`。
- `releases/gcc-16` 取本地 `5b20e84da8481892231706e9a002f3a1fd06e9d4`。
- `master` 取本地 `47ed7821b813d0b1e0bf876bcc62d607c5519bf2`。
- 对每个候选来源，分别对提交与父提交执行限定路径的 git diff，按文件核对增删行的内容、顺序及符号。以下引用的是匹配的提交，不能据此推断某分支已经合入它。

### 实测

R 使用 GCC 14.2.0（x86_64-tizen-linux-gnu）。通过 -nostdinc++ 分别指定 S0、L1F3 的头文件和目标配置目录。两组共用汇编器、启动文件和链接环境。每个自写测试覆盖 C++17、20、23 的普通模式与 _GLIBCXX_DEBUG 模式。

- 自写测试。S0 有 32 次运行通过、20 次因宏未启用跳过接口、8 次编译失败。L1F3 有 40 次运行通过、20 次因宏未启用跳过接口。
- 材料涉及的 37 个测试文件。S0 有 11 次运行通过、25 次仅编译通过、105 次编译失败、14 次运行失败。L1F3 有 59 次运行通过、96 次仅编译通过。
- allocator.cc 使用没有默认构造函数的有状态分配器，逐次注入分配失败并检查剩余分配数。S0 在六个配置中都尝试无参构造分配器，编译失败。L1F3 全部运行通过。propagation.cc 同时检查复制与移动赋值中传播开关的两种取值，两个版本均通过。
- deque.cc 将两个元素插入双端队列中间，同时检查返回迭代器和元素数量。S0 的两种 C++23 配置均编译失败，诊断涉及初始化列表。L1F3 均运行通过。ranges.cc、append.cc、priority.cc、associative.cc 分别覆盖向量中间插入与空区间、单遍输入、优先队列及关联容器，两套头文件的 C++23 普通与调试配置均通过。
- exceptions.cc 在向量扩容时向复制构造注入异常，核对原元素与存活对象数。containers.cc 检查不同分配器下的位向量移动构造、双端队列自引用插入及哈希容器赋值。两套头文件均通过。
- abi.cc 在六组同配置对照中得到相同的九种类型大小、对齐、移动和默认构造相关性质、聚合性质及探针符号名。特性宏 __cpp_lib_containers_ranges 的可见性及值也一致。普通与调试模式分别比较。

### 逐项依据

以下沿用材料顺序，从 01 编号。三个分支依次为 GCC 15、GCC 16 和 master。对每个修改区间，先映射到 S0 和 L1F3 的行号，再从分支对照差异中统计两类行。第一项为分支上仍保留的 S0 删除行数，第二项为分支相对 L1F3 有差异的新增行数。两个数均为零只说明所检查的改动行吻合。测试数包含不同语言版本、调试模式和附加选项，按成功数与执行数列出。

**01　libstdc++: Keep equivalent keys together on list assignment**

上游 `6fe333c47b3f0fdbf7762c92af910e70c05efd1e`。本地 `2f7c75dd7016`。
位置示例为L1F3 bits/hashtable.h L626–629。三个分支的行数分别为 2／5、2／5、2／5。
本项有行在系列内部被再次改写，统计只计入能够映射到两个端点的行。
测试 `initializer-list-key-groups.cc`，S0 0/6，L1F3 6/6。

**02　libstdc++: Fix regression in std::uninitialized_fill for C++98 [PR120931]**

上游 `82619362dbde7ff28d164c73b6259bda477971da`。本地 `328103867232`。
位置示例为L1F3 bits/stl_uninitialized.h L64–65。三个分支的行数分别为 0／2、0／2、0／2。
测试 `120931.cc`，S0 6/6，L1F3 6/6。

**03　libstdc++: Fix std::deque::emplace calling wrong _M_insert_aux [PR90389]**

上游 `512c176f972d666185635a6ece591b09ce4fa497`。本地 `adebb57b31ac`。
位置示例为L1F3 bits/deque.tcc L203–204、L1F3 bits/stl_deque.h L2161–2164。三个分支的行数分别为 0／0、0／0、0／1。
测试 `90389.cc`，S0 0/6，L1F3 6/6。

**04　libstdc++: Support maps deduction from_range of tuples.**

上游 `a74a7d0558ba069171eeda4cac2aa12f3438a820`。本地 `0aa008238c09`。
位置示例为L1F3 bits/ranges_base.h L1085、L1F3 bits/stl_iterator.h L2984–2986。三个分支的行数分别为 4／9、0／0、0／0。
测试 `from_range.cc` 等 5 个文件，S0 0/10，L1F3 10/10。

**05　libstdc++: Preserve the including file's pedantic diagnostics**

上游 `2d14f4515bf642e5f914f0e1bd830bac9bd99539`。本地 `62bd01145a6a`。
位置示例为L1F3 bits/ranges_base.h L74。三个分支的行数分别为 12／3、9／3、9／3。
测试 `diagnostic-scope.cc`，S0 5/5，L1F3 5/5。

**06　libstdc++: Exercise both deque range insertion paths**

上游 `c2acd152ab6c3f53a91b35c6d128ff526111c47f`。本地 `0961c92251e7`。
此项只涉及测试。三个分支与 L1F3 的相关测试文件依次为有差异、有差异、有差异。
测试 `insert_range_overloads.cc`，S0 0/2，L1F3 2/2。

**07　libstdc++: Guard reused nodes during unique-key list assignment**

上游 `bdc219886f8b44e32ce616304228ab6da31d9593`。本地 `9cf11c06ad52`。
位置示例为L1F3 bits/hashtable.h L630–632。三个分支的行数分别为 0／3、0／3、0／3。
本项有行在系列内部被再次改写，统计只计入能够映射到两个端点的行。
测试 `assign-throw.cc`，S0 0/6，L1F3 6/6。

**08　libstdc++: Balance diagnostic state in hashtable.h**

上游 `bbc5a4ead02e2d7065ce43e8de74e78dd4d601f6`。本地 `415b8a0b7fb3`。
位置示例为S0 bits/hashtable.h L1078。三个分支的行数分别为 1／0、1／0、1／0。
测试 `diagnostic-scope.cc`，S0 7/7，L1F3 7/7。

**09　libstdc++: Limit container header requests to intended features**

上游 `ce87cdbdaa08b040436aba4705e2770b4d5ea7f2`。本地 `44a22d2449c4`。
位置示例为S0 std/deque L71–72、S0 std/forward_list L48–49、S0 std/list L72–73、S0 std/map L72、S0 std/set L72、S0 std/unordered_map L49、S0 std/unordered_set L49。三个分支的行数分别为 10／0、10／0、10／0。
测试 `range-macros.cc`，S0 0/6，L1F3 6/6。

**10　libstdc++: Missing 'constexpr' in vector's from_range ctor [PR119282]**

上游 `26ef2137f8a334cf2d423a980a9527add4146139`。本地 `7cf1edfecf3c`。
位置示例为S0 bits/stl_vector.h L784。三个分支的行数分别为 0／0、0／0、0／0。
本项有行在系列内部被再次改写，统计只计入能够映射到两个端点的行。
测试 `1.cc`，S0 0/2，L1F3 2/2。

**11　libstdc++: Fix vector(from_range_t, R&&) for exceptions [PR120367]**

上游 `9a8108feba432e47359e3381c52b5d5ffd8a1a23`。本地 `a7bac1363f36`。
位置示例为L1F3 bits/stl_vector.h L764。三个分支的行数分别为 0／0、0／0、0／0。
本项有行在系列内部被再次改写，统计只计入能够映射到两个端点的行。
测试 `from_range.cc`，S0 0/2，L1F3 2/2。

**12　libstdc++: Include missing algorithm header in priority_queue tests.**

上游 `51b55a84f9a085333e80a943ed61844e8aac146e`。本地 `c3af1e4bdfbc`。
此项只涉及测试。三个分支与 L1F3 的相关测试文件依次为相同、相同、相同。
测试 `push_range.cc`，S0 2/2，L1F3 2/2。

**13　libstdc++: Cast difference_type for insert_range unordered non-unique containers [PR119358]**

上游 `1481b5124fa26c7065848a95b66e90804eb749e0`。本地 `702309d17f6e`。
位置示例为L1F3 bits/unordered_map.h L1845、L1F3 bits/unordered_set.h L1547。三个分支的行数分别为 0／0、0／0、0／0。
测试 `from_range.cc` 等 2 个文件，S0 0/4，L1F3 4/4。

**14　libstdc++: Fix std::vector<bool>::emplace to forward parameter**

上游 `366b22fc9742c217f1abdcd1638a4c4101d41a06`。本地 `29b1ed6c0fb0`。
位置示例为L1F3 bits/stl_bvector.h L1489。三个分支的行数分别为 0／0、0／0、0／0。
测试 `emplace_rvalue.cc`，S0 0/6，L1F3 6/6。

**15　libstdc++: Fix return value of vector::insert_range**

上游 `c1799de54174b716df0b51c449edbac3fc8e0cb0`。本地 `feda94d90275`。
位置示例为L1F3 bits/stl_bvector.h L1334、L1F3 bits/vector.tcc L987。三个分支的行数分别为 0／0、0／0、0／0。
测试 `insert_range.cc` 等 2 个文件，S0 0/4，L1F3 4/4。

**16　libstdc++: Fix-self element self-assigments when inserting an empty range [PR121313]**

上游 `a5dffb7e98b611b6b6b6ed48e006b6eb606adcb6`。本地 `526931f4e31c`。
位置示例为L1F3 bits/vector.tcc L994–999。三个分支的行数分别为 0／0、0／0、0／0。
测试 `insert_range.cc`，S0 0/2，L1F3 2/2。

**17　libstdc++: Fix std::vector::append_range for overlapping ranges**

上游 `cd7560b019800cc1e9fe762a1334e6b03abaabc8`。本地 `eb02f6d23408`。
位置示例为L1F3 bits/stl_bvector.h L1029–1047、L1F3 bits/stl_vector.h L1651–1653、L1F3 bits/vector.tcc L1100、L1F3 debug/vector L877。三个分支的行数分别为 0／2、0／2、0／6。
测试 `append_range.cc` 等 3 个文件，S0 2/6，L1F3 6/6。

**18　libstdc++: Fix std::unordered_set::emplace optimization [PR117686]**

上游 `5f79ddd0edccf682222fbd2655e1c333795518ab`。本地 `2390d7a9013f`。
位置示例为L1F3 bits/hashtable.h L2229。三个分支的行数分别为 0／0、0／0、0／0。
测试 `117686.cc`，S0 0/6，L1F3 6/6。

**19　libstdc++: Add missing constraints to vector and deque deduction guides**

上游 `42d241171690a13cbabcdab8289b7787f0f05be5`。本地 `4f8a97f6b11e`。
位置示例为L1F3 bits/stl_deque.h L2386、L1F3 bits/stl_vector.h L2299、L1F3 debug/deque L715、L1F3 debug/vector L1002。三个分支的行数分别为 4／4、4／4、0／0。
测试 `deduction_c++23.cc` 等 2 个文件，S0 0/4，L1F3 4/4。

**20　libstdc++: Fix std::uninitialized_value_construct for arrays [PR120397]**

上游 `f7b76c0076405cbcc9a13d17586d87c6d084079a`。本地 `9d26099bdf35`。
位置示例为L1F3 bits/stl_uninitialized.h L123–127。三个分支的行数分别为 0／20、0／0、0／0。
测试 `120397.cc` 等 2 个文件，S0 8/12，L1F3 12/12。

**21　libstdc++: Implement missing allocator-aware constructors for unordered containers.**

上游 `4745fd564e19542dfcd7431fbaebadcb81f2247d`。本地 `2f4c9348cccc`。
位置示例为L1F3 bits/unordered_map.h L254–261、L1F3 bits/unordered_set.h L248–255、L1F3 debug/unordered_map L174–179、L1F3 debug/unordered_set L169–174。三个分支的行数分别为 0／177、0／0、0／0。
测试 `66055.cc` 等 8 个文件，S0 0/48，L1F3 48/48。

**22　libstdc++: Suppress -Wclass-memaccess warnings in bits/stl_uninitialized.h**

上游 `924bde967fe8ac17cf66f2b2180b611c1a608b99`。本地 `1df12c5e2019`。
位置示例为L1F3 bits/stl_uninitialized.h L241。三个分支的行数分别为 0／3、0／0、0／0。
测试 `raw-copy-diagnostic.cc`，S0 6/7，L1F3 7/7。

**材料外提交　libstdc++: Fix overflow in std::vector<bool> constructors (CVE-2026-114691)**

上游 `113267c8b074d71c2594757e4cfb426823f84f66`。本地 `ad3de92ca127`。
位置示例为L1F3 bits/stl_bvector.h L712。三个分支的行数分别为 0／0、0／0、0／0。
由 containers.cc 的位向量边界用例覆盖，两组均为 6/6。

## 无法验证的项

- 本轮只替换头文件，未对两套完整动态库分别重建和检查导出符号、符号版本及跨版本二进制混用。探针结果不能证明完整 ABI 兼容。
- C++17 和 C++20 中未启用 C++23 容器区间接口，对应测试只验证宏门控。材料中的测试按源文件目标版本筛选，直接编译或运行，未执行完整 DejaGNU 测试套件。
- 分支差异可能来自不同上下文、后续改写或缺少相同实现。行级统计不能单独证明语义差异。系列内部先添加后改写的行保留在逐提交核对中，不计入分支行数。

逐项行号和上游依据见 tools/bolt/results/task246/r2-logs/comparison.json。各配置结果及首条失败诊断见同目录 test-results.tsv，类型探针记录见 abi.txt，编译环境见 environment.json。
