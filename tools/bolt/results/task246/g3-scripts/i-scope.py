import csv,os
from pathlib import Path
O=Path(os.environ['O'])
ts=list(csv.DictReader((O/'g3-titles.tsv').open(),delimiter='\t'))
scope="""A 0d24f8c06 改写初始化列表赋值，无序多键容器误用唯一键插入。R 不走这条路径。
A fba5a5e88 重写 uninitialized_fill 后 C++98 的窄字符回退错误，R 无新分派。
B R 已有 PR90389 的变参重载冲突。S0 的 deque.tcc 第 940 行已调用缺失的 _M_emplace_aux，L2 0043 PR118087 又直接修改它。去掉 0003 后该补丁无法应用，故保留在 L1。
A 43d847c42 引入 from_range 的键和值别名，R 无这组推导。合并的迭代器修正也影响旧模式。
A 036bf44b8 的 ranges_base.h 适配泄漏诊断状态，R 无此处非配对 push。
A 6a021d117 新增的 deque::insert_range 有前向和单遍两条路径，R 没有该接口。补测 S0 对缺失 helper 的调用。
A L1 初始化列表复用节点后遇 rehash 抛异常会失去所有权，R 的赋值实现不同。
A L1 哈希插入重构在 erase 前遗留多余的诊断 pop，R 未破坏包含者设置。
A 036bf44b8 调整容器特性宏时额外请求了无关宏，R 无此请求组合。
A a9e35e4a3 新增 vector(from_range) 的清理守卫不能常量求值，R 没有该构造函数。
A a9e35e4a3 新构造路径中分配守卫与基类重复释放，R 没有该构造路径。主修复为 PR120367。
A 9f9e549aa 随 range 接口带入的 priority_queue 测试漏含 algorithm，R 无对应测试。
A R 的旧长度构造也受影响，a9e35e4a3 新增的 vector<bool>(from_range) 同样绕过检查。上游统一修正两个入口，保留完整提交。
A 3714bd73e 和 68b43d9b5 新增多键 insert_range 的距离不能隐式转成 rehash 参数，R 无该入口。
A R 已有 emplace 转发缺陷，但 a9e35e4a3 的新单遍 insert_range 经 vector(from_range) 直接调用 emplace_back(*__first)。缺少此修复时 L1 和 L2 的随附测试 G12b 都失败，因此是 L1 范围实现的必要修复。
A a9e35e4a3 引入的 vector::insert_range 返回推进后的迭代器，R 无该接口。
A L1 新增 vector 范围插入在长度为零时自移动，R 没有该范围接口。
A L1 新增 append_range 扩容使重叠来源失效，R 没有该接口。调试迭代器失效检测随主修复调整。
A e271088cb 引入 __is_key_type<pair<_Args...>> 快路径，R 无此优化。set 的 pair 键被误判。
A a9e35e4a3 与 6a021d117 新增范围推导指引漏约束分配器，R 无对应指引。
B R 的 deque::_M_range_insert_aux 已将零距离迭代器对交给中间插入。S0 的 insert_range 前向分支明确判断 __n != 0，单遍分支只循环非空输入。
A cddd91bb3 引入的 _UninitDestroyGuard 在 C++17 不能销毁数组，R 没有该守卫。
B R 缺迭代器对或初始化列表加分配器的构造。c8bebd614 只增 from_range 重载，本补丁完成 LWG2713 的另一部分，没有修改回移的重载。L2 0009 的两份 deduction.cc 直接构造 (first,last,alloc)，因此保留在 L1。
C fba5a5e88 重构后恢复 deque 分段复制快路径并清理未用变量，改善性能，无正确性修复。
B R 的 forward_list::assign 已用右值目标判断可赋值性，旧代码也会误选已删除的左值赋值操作。
B R 两种哈希缓存策略的默认局部迭代器已漏初始化桶成员，复制奇异迭代器会读取未初始化值。
B R 的表相等比较已经跨表使用缓存 hash code，带不同种子的哈希器可得错误结果。
A fba5a5e88 的原始内存算法增加触发 -Wclass-memaccess 的内建调用。局部屏蔽该回移引入的误诊，避免 -Werror 构建回退。
C R 的 basic_string::_M_set_length 也先写长度。交换长度与结尾字符的写入顺序只影响优化和机器码。""".splitlines()
assert len(scope)==29
with (O/'g3-scope.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow(['v2_no','class','series','v3_no','primary','subject','evidence'])
 for t,r in zip(ts,scope):
  w.writerow([t['v2_no'],r[0],t['v3_layer'],t['v3_no'],t['primary'],t['v3_subject'],r[2:]])
covers={
'l1':('Corrections to the C++23 container range backport','''Apply to 0d24f8c06f5fdd7a6b87b832dc3afacf07328fb4. This series
repairs the range constructors, modifiers, deduction guides and
supporting changes to raw storage, hash tables and diagnostics.
Patch 0013 includes the size checks for both packed-vector constructor
paths (CVE-2026-114691).

Patch 0003 is a prerequisite carried forward from older code.
PR90389 also affects GCC 14.2. The single-pass deque range insertion
already calls _M_emplace_aux and patch 0043 of the next layer changes
that helper for allocator-aware construction. Without the rename, the
call has no definition and that patch does not apply.

Patch 0015 fixes forwarding in the packed-vector emplacement functions.
The single-pass range constructor calls emplace_back directly. Without
this fix, insert_range rejects valid input with an rvalue-only
conversion to bool, including the test shipped with the range code.

Patch 0022 completes the older allocator overloads from LWG 2713.
The unordered map and multimap deduction tests in L2 patch 0009
construct containers with two iterators and an allocator and require
those overloads.

Compatibility

Patch 0004 also affects C++17 and C++20 iterator deduction. Supplying
an allocator for the previous pair type may fail. A mapped reference
now deduces a value, so writes may cease to alias the input. Specify
the intended container type where that matters.

The optional series contains independent maintenance fixes.
The existing experimental socket acceptor close(error_code&) issue
remains outside this series.
''','''
Remaining verification

Run full Base and Unified QB builds on all three target architectures,
including llvm in each build. Run the complete libstdc++ make check
suite with DejaGnu.
'''),
'l1-opt':('Optional maintenance on top of the container range fixes','''Apply after L1 v3 and before L2 v3 if these fixes are wanted. L2 also
applies directly to L1 v3. The numbers in parentheses refer to v2.
These changes address independent GCC 14.2 issues or performance.
They can be evaluated separately from the range backport.

0001 (0021) skips empty deque iterator pairs to prevent self-assignment.
The new middle insert_range path already checks for an empty input.

0002 (0024) restores block transfers for segmented deque iterators and
removes an unused variable. The generic copy is correct but slower.

0003 (0025) checks assignment to an lvalue in forward_list::assign.
The existing overload can select a deleted operator independently of
the new range modifiers.

0004 (0026) initializes bucket state in both kinds of local iterator.
Copying singular iterators exposed the problem in the original library.

0005 (0027) handles cached hashes correctly when comparing tables
with distinct stateful hashers. The old equality path was already
affected and does not depend on range insertion.

0006 (0029) stores the string terminator before the length to improve
optimization. This changes machine code for inlined std::string
operations. Packages relying on BOLT profiles, including llvm, can
lose profile matches. Reassess profile reuse before enabling this
optimization and regenerate profiles where necessary.
''',''),
'l2':('Flat containers, mdspan and ranges algorithms','''Apply on L1 v3, with or without the optional maintenance series.
The first 54 patches integrate the C++23 features and prerequisites.
Patches 0004 and 0009 use the deduction changes in L1 patch 0004.
Patch 0043 uses the deque helper introduced by L1 patch 0003.
The remaining changes cover buffer allocation, proxy moves, sentinels,
index conversions, exception guarantees and flat container fixes.
The GNU temporary_buffer size query remains available.

Known limitations

Direct testing against the upstream releases/gcc-16 branch still has
38 failures. They have not been individually attributed. The flat
container feature-test macros report 202511L after P3567R2. Tests
requiring 202207L exactly will reject those values. C++26 constexpr
flat containers, padded layouts, submdspan and mdspan::at are outside
this series. Some tests require newer support headers. Direct runs
do not verify the complete DejaGnu diagnostic expectations.

The L1 iterator deduction changes also apply here. Patch 0015 of L1
provides the packed-vector forwarding needed by single-pass ranges.
The pre-existing experimental socket acceptor close(error_code&)
issue remains open.
''','')}
for layer,(subject,body,tail) in covers.items():
 items=sorted((t for t in ts if t['v3_layer']==layer),key=lambda t:t['v3_no'])
 letter=f"From: Hao Lin <hao.lin@samsung.com>\nSubject: [PATCH v3 00/{len(items):02}] libstdc++: {subject}\n\n"+body+'\nPatches\n\n'+''.join(f"{t['v3_no']} {t['v3_subject']}\n" for t in items)+tail
 (O/'g3-patches'/layer/'0000-cover-letter.txt').write_text(letter)
