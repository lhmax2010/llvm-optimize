External independent review, received 2026-12-29
审查完成。**这套修复系列可以保留，但按现状不建议发布。** 五个补丁修的都是真缺陷，也都修对了；但合入之后的树上，我仍复现出内存破坏、元素丢失和一处节点泄漏。

**验证方法：** 我从 GCC 14.2.0 标签出发，按清单重建了两层，再用 GCC 14.2 编译器实测。你们的 5 个补丁能干净地打上去。重建树不是 Tizen 原树，只测了 x86-64。

## 问题表

| ID | 严重性 | 位置 | 问题 | 证据 | 建议修复 | 置信度 |
|---|---|---|---|---|---|---|
| F1 | Blocker | L1 `a9e35e4a38f`，`_M_range_initialize_n` | `vector(from_range, r)` 的元素构造抛异常时，析构函数会销毁未构造的元素 | ASan 报 double-free，打上 L2 后仍在 | 移植 `04f2be72b1d`（PR120367），需小幅适配 | High |
| F2 | Blocker | L1 `vector<bool>` 的 from_range 构造函数 | 长度接近 `SIZE_MAX` 时字数回绕，写越界（CVE-2026-114691） | ASan 报 heap-buffer-overflow；14.2.0 原有的 `(n, value)` 构造函数也不抛 `length_error` | 移植 `2fd8866591b`，可直接打上。gcc-14 分支的 `08f9fae91` 应该不含 from_range 这一处 | High |
| F3 | Blocker | L1 `vector::insert_range` | 插入空 range 会让元素自移动赋值 | `vector<vector<int>>` 的元素被清空 | 移植 `cc54f2f47e6`（PR121313），可直接打上 | High |
| F4 | Major | L2 `ac1bd69a190` | `ranges::stable_sort` 拿不到临时缓冲区时无限递归 | C++20 下栈溢出，14.2.0 正常。旧头文件编译的 TU 也可能链接到这个有缺陷的同名实例 | 移植 `630c1bfbb5b`（PR123180），可直接打上 | High |
| F5 | Major | 补丁 1，唯一键分支 | `__roan(__e)` 返回的节点没有保护，rehash 分配失败时泄漏 | 空的 `unordered_set/map` 赋值 `{1}` 且第二次分配失败时泄漏 1 个节点；14.2.0 不泄漏 | 唯一键分支也用 `_Scoped_node`；我在副本上验证过，泄漏消失 | High |
| F6 | Major | L1 `vector::append_range` | range 与自身重叠时先扩容后读取 | `v.append_range(std::span(v))` 报 use-after-free | 移植 `d4f7d18b3ed`，需适配 | High |
| F7 | Major | L2 `31e5951ef0b` | `ranges::shuffle` 不再接受 non-sized 的随机访问 range | C++20 的 `take_while` 视图在 14.2.0 能编译，L2 报错 | 移植 `349affa42c9`、`0067696c677` | High |
| F8 | Major | L1 vector 和 unordered multi 容器 | 合法代码被拒绝 | `join \| ranges::to<vector>` 不能用于常量求值（PR119282）；差值类型为 `__max_diff_type` 时 `insert_range` 编译失败（PR119358） | 移植 `2f03a8d7be9`、`3b32473d3e4`，都可直接打上 | High |
| F9 | Major（仅当 L1 单独发布） | L1 `vector<bool>` | `insert_range` 返回错误的迭代器；`emplace_back` 不转发右值 | L1 自带的 4 个 `vector<bool>` 测试编译失败；L2 的 `1f3493581aa`、`f6fd4aa60e0` 才修复 | 把这两个提交移入修复系列 | High |
| F10 | Major（流程） | 包 2 的 2B、2D | 描述的是 **rebase 之前**的 L2 | `f45f937bc6d` 仍在删除补丁 4 已删掉的行；`b2ca4405f60` 与补丁 3 相同，却标为 IDENTICAL | 重新生成差异包，核对 `f45f937`、`d7840c8`、`b2ca440` 没有回退补丁 3、4 | High |
| F11 | Major | L2 `<mdspan>` | 缺 PR121061 的两个修复 | 只能以右值转换为整数的索引类型编译失败，GCC 16 正常 | 移植 `1eee8430794`、`29d53f6213e`，需适配 | High |
| F12 | Minor | 补丁 5 的测试 | 默认配置下不会执行 | `v3-minimum-std` 只匹配 `{ target c++20`，不匹配 `{ target { c++20 && …`，于是按 C++17 运行并得到 UNSUPPORTED；没有 `__int128` 的 32 位目标上也不运行 | 改用 `{ target c++20 }`，触发代码改为 `int z[0];`（已验证修复前无警告、修复后有） | High |
| F13 | Minor | 补丁 1、3、4 的测试 | `dg-options` 写死 `-std`，每个测试只跑一种模式 | 与"C++11 到 C++26 都验证"的说明不符，除非手工跑过 | 删掉 `-std=…` | High |
| F14 | Minor | L1 测试 | 两个测试在 L1 上编译不过 | `vector/cons/from_range.cc` 调用缺参数；`priority_queue/members/push_range.cc` 缺 `<algorithm>`。前者坏掉会掩盖 F1 | 取 GCC 15 分支的版本 | High |
| F15 | Minor | 补丁 4 的提交说明 | 只提 C++23，实际也改变 C++17/20 | 迭代器推导由 `map<int, const long>` 变为 `map<int, long>`；GCC 15 未改 | 写明这是 LWG 4223 在旧模式下的行为变化 | High |
| F16 | Minor | L2 提交顺序 | 中间提交不能编译 | 从 `1a0d7778803` 起 `<mdspan>` 报错；从 `7c231e4c19b` 起 `std::stable_partition` 报错；分别到 `80342769f28`、`b734d4ddaf2` 才恢复 | 前者的辅助函数提前，后者并入改名提交 | High |
| F17 | Minor | L2 `7c231e4c19b` | 公开扩展 `__gnu_cxx::temporary_buffer` 失去 `requested_size()` | 14.2.0 能编译，L2 报错，与"旧模式行为不变"冲突；上游也如此 | 在 `ext/memory` 加转发函数，或记录为例外 | High |
| F18 | Minor | L1 `036bf44b878` | 夹带了无关的宏 | 7 个头文件从 C++11 起新定义 `__cpp_lib_allocator_traits_is_always_equal`，`<vector>`、`<string>` 却没有；`<deque>`、`<list>`、`<forward_list>` 还残留 `__glibcxx_want_algorithm_default_value_type` | 删除，或补全并写进说明；补丁 5 只清理了一部分 | High |
| F19 | Minor | L2 flat 容器 | 未移植 P3567R2（`f46eccc9409`） | 缺 `insert_range(sorted_unique, …)` 和抛异常移动时的不变量保护，`test14` 因此被删 | 移植，或记录为已知限制 | Medium |
| F20 | Nit | 0058 的提交说明 | "从 `8c71d18f540` 原文照搬"不成立 | 该提交的版本没有 `remove_cvref_t`、LWG 4020/4314 处理；现文本与 GCC 16 一致 | 更正来源 | High |
| F21 | Nit | L2 `edc8e3d9cc0` | 混入 `#if __glibcxx_submdspan` 代码块 | 该宏在此树中未定义，是死代码 | 删除 | High |
| F22 | Nit | 补丁 1、2、3 的说明 | 补丁 2 同时写"非 cherry-pick"和 "cherry picked from"；补丁 3 没说明换掉了上游测试 `90389.cc`；补丁 1 没说明这是相对 14.2 的回归 | 见各补丁正文 | 改写 | High |

## 第 9 问：上游是否有同样的缺陷
有。补丁 1 的测试在 GCC 15、16 和 master（`47ed7821b81`）上都失败，在 14.2.0 上通过，所以这是 GCC 15 重构引入的回归。F5 的泄漏在这三个分支上也能复现。两者都值得报给上游。

## 逐补丁结论
- **补丁 1：** multi 分支正确，异常安全，并恢复了 14.2.0 的元素顺序。问题是 F5、F13、F22。
- **补丁 2：** 代码没有发现问题，只有说明问题（F22）。
- **补丁 3：** 代码没有发现问题，只有测试和说明问题（F13、F22）。
- **补丁 4：** 推导结果正确，C++17 和 debug 模式也对。问题是 F13、F15。
- **补丁 5：** 修复正确，三棵树里 pragma 的 push/pop 都已配平。问题是测试（F12）和清理不全（F18）。

## 已检查且正确
- 新增和修改的测试在修复前全部失败、修复后全部通过，普通与 debug 模式一致。
- 20 余种容器的大小、对齐和派生类偏移与 14.2.0 相同，含 debug 和 COW 字符串；L2 也相同。
- 16 个库源文件的符号对比只少了两个弱符号；它们不在版本脚本里，系统的 `.so` 也没有导出。
- 与 gcc-14 分支对比，抽测的容器在 C++98、11、17 下没有新增失败；C++23 下只有 F9、F14 的 6 个。
- from_range 测试在普通、debug、COW 三种模式下结果一致，各 39/41 通过，另两个属于 F9、F14。
- L2 的 flat 容器和 mdspan 测试通过，抽测的 C++20 算法测试没有新增失败。
- `__cpp_lib_containers_ranges` 在抽查的 6 个头文件里只在 C++23 定义。

## 无法验证
- **真实的 Tizen 树：** 需要 `49c5060508c` 和 rebase 后的 L2，才能确认冲突处理和 Tizen 自有补丁的影响。
- **完整的 ABI：** 需要整体构建后运行 `make check-abi`；`thread.cc`、`fs_ops.cc`、`tzdb.cc` 在我的环境里编译不了。
- **32 位 ARM：** 需要目标工具链。
- **完整测试集：** 本机没有 DejaGnu，我用自写脚本只跑了相关目录。
- **move-only 值的 `flat_map` 区间插入：** L2 和 GCC 15 都编译失败，应是上游限制；GCC 16 的头文件在我的环境里编译不了，无法确认。

## 建议顺序
1. 先把 F1–F3、F5、F6、F8 加入修复系列；L1 若单独发布，再加 F9。
2. L2 合入前补上 F4、F7、F11。
3. 用 rebase 后的 L2 重新生成差异包，再审一次。

复现程序在 `/tmp/claude-1000/s/666993651042/scratchpad/probe`，这是临时目录，要保留请尽快拷走。