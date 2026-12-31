# 第三轮审查（claude）：libstdc++ range 回移修正 v4，本轮改动的 9 个补丁

**结论：9 个补丁都达到了各自的目的，没有 Blocker。** 建议合入前处理 C1 和 C2：

- C1：`deque::insert(pos, 0, x)` 仍会清空元素，与 0025 是同一类缺陷。14.2.0 就有，不是本系列引入的。
- C2：0024 在一种很少见的用法下会静默写入错误数据，是相对 14.2.0 的回归，改一行即可。

**验证基础**

- 从 `0d24f8c06f5` 起依次应用 zip 中 l1 的 25 个补丁，每一步的 tree 哈希都与 `l-am-trees.tsv` 的 L1F4 记录一致，最终为 `ac748824d463`。审查包中的 9 个补丁与 zip 内容相同。
- 编译器为 GCC 14.2.0（x86-64），头文件取自上述各个状态和基线 `49c5060508c`。
- 测试由自写脚本 `tests/run.py` 运行，**不是 DejaGnu**。它识别 `dg-options` 里的 `-std` 和 target 选择器，出现多余警告算失败。

下文的 s07、s24 等表示应用到第 7、24 个补丁后的状态，s25 是完整 l1。

## 发现

| ID | 级别 | 位置 | 问题 | 证据 | 建议修法 | 置信度 |
|---|---|---|---|---|---|---|
| C1 | Major（14.2.0 原有，上游也未修） | 0025 未覆盖：`deque.tcc` 的 `_M_fill_insert` | 在中间位置调用 `insert(pos, 0, x)` 会自移动赋值，元素被清空。0025 只修了迭代器区间和 initializer_list 两条路径 | `tests/deque_zero_insert.cc`：`deque<vector<int>>` 有 5 个元素，在 4 个中间位置各试一次，基线、s24、s25、GCC 15 全部损坏。master 的 `_M_fill_insert` 也没有 `n == 0` 检查（只读了代码） | 在 `_M_fill_insert` 开头加 `if (__builtin_expect(__n == 0, 0)) return;`，并报上游。已在副本上验证，C++11/17/23 通过（`tests/suggested-fixes.diff`） | High |
| C2 | Minor（相对 14.2.0 的回归，上游 15/16/master 代码相同） | 0024：`basic_string.h` 的 `_S_copy_range`，`cow_string.h` 的 from_range 构造函数 | 新条件只要求 `data()` 能转换为 `const _CharT*`，去掉了元素类型相同的检查。`Derived*` 可以转换为 `const Base*`，于是对大小不同的元素做了按字节拷贝，结果错误且没有诊断 | `tests/string_derived_range.cc`：源为 1,2,3，s23 得到 1 2 3，s25 得到 1 100 2，两种 ABI 都如此。`tests/string_derived_to.cc`：`ranges::to` 在 14.2.0 正确，在 s25 和 GCC 15 错误。只影响以类类型作字符、源为其派生类连续区间的代码，所以定为 Minor | 在两处 `requires` 中加回 `requires is_same_v<ranges::range_value_t<_Rg>, _CharT>;`，并报上游。已验证：本例、右值、volatile 用例在两种 ABI 下都通过 | High |
| C3 | Minor | 0008 的 `diagnostic-scope.cc` | 测不出本轮改动。v3 中放错位置的 `pop` 也能通过该测试，因为它只检查 push/pop 是否配平 | 把 v3 的 `hashtable.h` 换入后测试仍 PASS，而 `-Wsystem-headers` 下有 9 条 `-Wc++17-extensions`。提交说明写的 C++11/14 检查没有对应测试 | 加入 `tests/diagnostic-scope-2.cc`（`-std=gnu++11 -Wsystem-headers -Werror=c++17-extensions`）。它在 s07 和 v3 版本上失败，在 s08、s25 上通过 | High |
| C4 | Minor | 0018 的 `asan-append.cc` | 默认配置不带 `-fsanitize=address`，两处 poison 检查都被预处理掉，测不出 `REINIT` 是否存在 | 从 s25 删掉该行 `REINIT`：默认运行仍 PASS，加 `-fsanitize=address` 后在第 24 行失败；s25 带 ASan 通过 | 在支持 ASan 的目标上把 `-fsanitize=address` 写进测试选项；做不到时，在提交说明中写明必须另跑一次 ASan 配置 | High |
| C5 | Minor | 0024 的测试与标题 | 标题是"从 volatile char* 构造"，但测试没有 volatile 或需要显式转换的元素，迭代器对构造 `string(volatile char*, volatile char*)` 也仍不能编译 | 上游测试 `tests/119748.cc` 在 s25 的 C++11/17/20/23 下失败，14.2.0 也失败，所以不是回归。range 部分本身正确：`tests/string_ranges.cc` 覆盖 volatile、代理、input-only，全部通过 | 二选一：标题改为只说 range 接口，并加入 volatile range 用例；或补上 `05d3aebe24b` 其余三处 `static_cast`。后者已验证，`119748.cc` 在两种 ABI 下通过 | High |
| C6 | Minor | cover letter 的重编译说明 | 只要求重编译使用 `vector<bool>` 的包，但 0025 等修复同样在内联模板里，新旧目标文件混链时可能选中旧代码 | `tests/mix.cc`：旧目标文件（s24）排在前面时，新编译的 `main` 仍得到损坏的 deque；顺序反过来则正常 | 把说明扩大到全部内联修复，至少点名 0001、0007、0025 | High |
| C7 | Nit | 0009 | `<scoped_allocator>` 仍未定义 `__cpp_lib_allocator_traits_is_always_equal`，标准的列表包含它，GCC 15 也定义了 | `tests/scoped_macro.cc`：基线和 s25 报缺失，GCC 15 通过。它不是容器头文件，不与 cover letter 矛盾 | 顺手加一行 want 宏和对应检查 | High |
| C8 | Nit | 0004 修改的 `from_range.cc` | 比较函数写成 `return lhs.state = rhs.state;`，是赋值而不是比较，比较器和哈希器的状态实际没有被检查 | 本树 8 个关联容器的 `from_range.cc` 都有，GCC 15 也有，GCC 16 已改为 `==`。四个 map 的 GCC 16 版本（`tests/gcc16_*`）在 s25 上全部通过 | 同步 GCC 16 的这几处测试修正 | High |
| C9 | Nit | 提交说明 | 0009 标题仍是"限制头文件请求"，而本轮主要是补宏。0016 写"修复前后各跑一次"，但新增的三个测试在 0016 之前就通过，只是补覆盖 | 0016 的 5 个测试在 s15 上：两个 `insert_range.cc` 失败，另外三个通过 | 改写这两处说明 | High |

## 逐补丁结论

| 补丁 | 结论 | 前后对比 |
|---|---|---|
| 0002 | 没有发现问题。C++98 分支恢复的 include 在 14.2.0 中本来就有 | 默认配置下按 gnu++98 运行；普通和 debug 模式都是修复前失败、修复后通过 |
| 0004 | 代码正确，见 C8 | C++17/20/23 共 17 项，修复前全部失败，修复后全部通过；debug 模式（C++17/23）修复后通过 |
| 0008 | 代码正确，见 C3 | 修复前失败，修复后通过 |
| 0009 | 代码正确，见 C7、C9 | 普通、debug、COW 都是修复前失败、修复后通过；只去掉 vector/string 的新增行，测试也会失败 |
| 0016 | 代码正确，见 C9 | 两个 `insert_range.cc` 修复前失败，修复后 5 个测试全部通过 |
| 0018 | 代码正确，见 C4 | 4 个测试在普通和 debug 模式下都是修复前失败、修复后通过；`debug-append.cc` 已不依赖 ASan |
| 0022 | 没有发现问题 | set 类的 10 项修复前失败，修复后全部通过；map 类因 0004 已先通过，符合拆分说明 |
| 0024 | 达到目的，但引入 C2，另见 C5 | 两种 ABI 都是修复前失败、修复后通过 |
| 0025 | 正确，但同类路径未覆盖，见 C1 | C++98/11/17/23 和 debug 都是修复前失败、修复后通过 |

## 检查后确认正确的项

- **0004 + 0022：** 四个头文件的改动合起来与上游 `1ecd95ea1e0` 逐行一致，拆分没有遗漏。四个 map 的 `deduction.cc` 与 GCC 16 分支相同。
- **0004 + 0022 的重载：** 抽查的原有构造写法（含 pmr 分配器）在 14.2.0 和 s25 上都能编译（`tests/ovl_old_calls.cc`）。`(b, e, 0, {})` 有二义性，但 14.2.0 也如此（`tests/ovl_brace.cc`）。
- **0008：** 在 `-std=c++11/14 -Wsystem-headers` 下，两个 unordered 头文件的 `-Wc++17-extensions` 为 0 条，与 14.2.0 相同；debug 模式也是 0 条。
- **0009：** C++98 下 `<vector>` 和 `<string>` 不定义该宏。
- **0016：** 新增的三个测试与 GCC 15 分支相同。
- **0018 的 `REINIT`：** 位置正确。带 ASan 和 `_GLIBCXX_SANITIZE_VECTOR` 时，运行期测试和常量求值都通过（`tests/asan_const.cc`）。
- **0018 的异常安全：** 逐次注入分配、拷贝和移动异常，没有泄漏，原有元素不变，前向区间扩容失败时大小也不变（`tests/append_exc.cc`，含 ASan 和 debug）。
- **0018 的 debug 包装：** 未扩容时迭代器保持有效，扩容后失效（`tests/debug_invalidate.cc`）。
- **0024：** 两处代码与 GCC 15、16、master 相同。自重叠的 `append_range`、`insert_range`、`assign_range` 结果正确。
- **0025：** 改动后的函数与 GCC 15、16、master 相同；中间位置的空 `insert_range` 和空 `erase` 也不损坏元素。
- **ABI：** 你们构建的 `libstdc++.so`（`gccbuild/R` 与 `gccbuild/L1F4`）导出的动态符号、版本和对象大小没有差异。容器布局与 14.2.0 相同，覆盖 C++11（普通模式）和 C++17/23（普通、debug、COW）（`tests/layout.cc`）。
- **原有测试：** 受影响的 12 个测试目录，用 14.2.0 和 s25 各自的头文件与测试各跑一遍（C++17/23 跑全部，C++98/11 跑其中 7 个）。没有新增失败；通过数 C++98 179→181，C++11 590→598，C++17 1175→1188，C++23 1269→1328。两边共有的失败（分别为 1、9、20、21 项）名称和原因都相同，但这些项没有起到验证作用。

## 无法验证的项

- **DejaGnu 实际运行：** 本机没有 `runtest`。需要完整的 `make check`，并设置 `GLIBCXX_TESTSUITE_STDS`。
- **`make check-abi`：** 我只比较了已构建 `.so` 的动态符号，没有重新构建，也没有核实 `R` 的确切源码状态。
- **32 位 ARM：** 只测了 x86-64，需要目标工具链。
- **GCC 16 和 master 的运行行为：** 它们的 `<string>` 不能用 14.2 编译器编译，C1、C2 对这两个分支的判断来自代码比较。
- **l1-opt、l2 以及另外 16 个 l1 补丁：** 不在本轮范围，只作为上下文使用。

## 复现

`tests/setup.sh` 重建各补丁状态的头文件树，`tests/before_after.sh` 做单个补丁的前后对比，`tests/suite.sh` 和 `tests/suite_cmp.sh` 跑原有测试并比较。需要用环境变量 `G14` 指向解包后的 GCC 14.2.0 的 `usr/`。补丁包和审查说明是未改动的输入副本，没有提交。
