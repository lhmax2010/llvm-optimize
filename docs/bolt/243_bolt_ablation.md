# 243 BOLT 参数消融

以 B 为主候选，逐项门禁与基准仍在进行。当前 LLVM 中 `hfsort+` 解析为 `cdsort`，因此 A 与 D 都是算法等价性对照。L3b 实际复用了 `PT_GNU_STACK` 表项，原 L3 的 RW 标记在 L3b 中缺失。

A 将函数排序从 cdsort 改为 hfsort+。B 新增 icf=1。C 新增 use-gnu-stack。D 组合 A 和 B。E 使用 icf=safe。BOLT 重写须有至少 17 GiB 内存上限。每个变体须通过 stale、strip、两版 patchelf 的 PHDR、显式 RW PT_GNU_STACK，以及 70 个留出 TU 的逐字节比较。
 [排序与 GNU_STACK 实现](../../tools/bolt/results/task243/bolt-option-source.txt) · [程序头与实际警告](../../tools/bolt/results/task243/baseline-program-headers.txt)

| 变体 | clang 字节数 | .text B | .bolt.org.text B | 折叠函数 | Chromium / L3（95% CI） | Tizen 177 / L3（95% CI） |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| A | 223987376 | 22009939 | 81011006 | 0 | 待实测 | 待实测 |
| B | 129981656 | 21758805 | 1979200 | 39069 | 0.9940 [0.9926, 0.9954] | 1.0083 [1.0062, 1.0105] |
| C | 221890224 | 22009939 | 81011006 | 0 | 待实测 | 待实测 |
| D | 待测 | 待测 | 待测或无此节 | 待测 | 待实测 | 待实测 |
| E | 待测 | 待测 | 待测或无此节 | 待测 | 待实测 | 待实测 |

A 的旧文本区结果为 `BOLT-WARNING: --use-old-text failed. The original .text too small to fit the new code using 0x200000 alignment. 83438222 bytes needed, have 81011006 bytes available. Rebuilding without --use-old-text may produce a smaller binary`。stale R 为 0.004608%，S/N 为 0.000000%。strip 通过。 两版 patchelf 的 PHDR 均通过。 PT_GNU_STACK 通过。 对象比较PASS。

B 的旧文本区结果为 `BOLT-INFO: using original .text for new code with 0x200000 alignment`。stale R 为 0.004608%，S/N 为 0.000000%。strip 通过。 两版 patchelf 的 PHDR 均通过。 PT_GNU_STACK 通过。 对象比较PASS。

C 的旧文本区结果为 `BOLT-WARNING: --use-old-text failed. The original .text too small to fit the new code using 0x200000 alignment. 83438222 bytes needed, have 81011006 bytes available. Rebuilding without --use-old-text may produce a smaller binary`。stale R 为 0.004608%，S/N 为 0.000000%。strip 通过。 PT_GNU_STACK 失败。

bolt-C 正确性门禁失败，队列停止。C PT_GNU_STACK gate requires one non-executable RW stack: clang

## B 与 E 的候选判定

先测 B，再按相同规程测 E，Chromium 40 TU 单核与 Tizen 177 TU 均在同一轮内配对。E/B 的体积比和两个 CPU 比均须落在 0.99–1.01 内，才能自动推荐 E。其他情况交由维护者决定。E6 等待该决定。

## ICF 与函数地址

固定的 LLVM 源码将数字 1 解析为 All，按函数指令、控制流和引用等条件检查等价后折叠。取地址排除只在 Safe 模式启用。代码会追踪数据重定位和非调用、非分支指令中的函数引用。All 可能合并可比较的函数地址。逐字节一致性仅能证明本次已测编译输入的可观察输出。 [源码摘录](../../tools/bolt/results/task243/icf-source.txt)

## HQ review draft

In this LLVM release, hfsort+ is a deprecated spelling of cdsort, so the ordering algorithm is unchanged. Identical code folding reduces code size and can coalesce function addresses in all mode. The GNU stack option reuses the PT_GNU_STACK slot for a new loadable segment. L3b no longer carries the explicit non-executable stack marker present in L3. The report records text-slot fit, file size, ELF checks, and paired compiler CPU time. Object equality checks cover the sampled translation units.

[日志与逐 TU 摘要](../../tools/bolt/results/task243/)
