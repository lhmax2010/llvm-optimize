# 241 Chromium 剩余差距与 Tizen 回退

L3b 体积减小 41.97%，通过 stale、strip、两版 patchelf PHDR 和 70 个对象一致性检查。性能结论待正式基准。

240 的单核 Chromium L3/G 为 1.0423，L3/L0 为 0.9615，Tizen 177 TU 的 L3/L0 为 1.014。续用 229 的 3% CPU、5% 墙钟和 10% P 核空闲忙碌比例准入。观察到选定核的 glibc 探测则重新等待。

## 磁盘

清理前可用 92,926,291,968 B，清理后 94,866,694,144 B，差值 1,940,402,176 B。只清理 240 的 G1 和两棵 Clang 构建目录。清理前通过摘要固定了 L0、L3、G、L3 的 BOLT 前 ELF、原始 profdata、fdata 和清单。收据、基准输入与 240 的 E3 证据仍在原处。暂停了 240 自己的整包磁盘等待单元，保证单重任务。 [清理](../../tools/bolt/results/task241/cleanup.json) · [保留资产](../../tools/bolt/results/task241/preserved.json)

E5 预计追加不超过 4 GiB。E3b 逐阶段按 34 GiB 语料、50 GiB LLVM 工作空间安排，跨阶段回收。整包预算含看门狗余量为 180,388,626,432 B，按当前 93,807,386,624 B 可用计仍差 86,581,239,808 B。239 另列约 17.70 GB 调试 RPM、9.03 GB 重复 Git pack 或索引副本、12.96 GB 其他属主 GBS 构建根。这三项未清理。 [239 清理记录](239_cleanup.md)

## E5

Google 对 PGO 后的 Clang 插桩，再用它经 CMake/Ninja 编译 Sema.cpp，合并按 PID 生成的 fdata。E3 用同一编译器训练 23 个 Tizen TU 和 15 个 Chromium TU。Google 的 PGO 训练另用 Blink layout_object.cc 的预处理输入。Google 链接指定 emit-relocs 和 -znow。E5 保持当前 L3 已带重定位的输入 ELF 和 E3 fdata，因此只比较 BOLT 重写选项。 [原脚本](../../tools/bolt/results/task241/google-bolt-source.txt)

| 参数 | Google | Tizen 发布 |
| --- | --- | --- |
| 块排序 | ext-tsp | ext-tsp |
| 函数排序 | hfsort+ | cdsort |
| 拆分 | split-functions、split-all-cold、split-eh | 相同 |
| 诊断和布局 | dyno-stats、use-old-text | 相同 |
| 代码合并与栈段 | icf=1、use-gnu-stack | 未指定 |
| 资源及拒绝过期 profile | 使用工具默认值 | thread-count=1、stale-threshold=5 |

E5 保留 1 worker 和 5% stale 门槛。E3 原 llvm-bolt 已由任务 240 清理，重放用保留的 LLVM 22.1.8 BOLT。候选通过门禁时追加同一工具的发布参数对照，避免把工具载荷差异算成参数收益。

L3b 大小为 129,980,760 B，L3 为 223,987,376 B。stale R 为 0.004608%，S/N 为 0.000000%。strip 加载等价通过。 [BOLT 与 strip 核对](../../tools/bolt/results/task241/L3b-rewrite.json)

原代码保留节 `.bolt.org.text` 从 81,011,006 B 降至 1,979,200 B。 [L3 节清单](../../tools/bolt/results/task241/L3-sections.txt) · [L3b 节清单](../../tools/bolt/results/task241/L3b-sections.txt)

- patchelf 0.16.1-1.13，通过。ELF_PHDR_PASS /home/linhao/Toolchain/development/llvm-optimize/archive/task241/local/e5/L3b-legacy.accel: PT_PHDR p_vaddr 0x40
- patchelf 0.16.1-2.2，通过。ELF_PHDR_PASS /home/linhao/Toolchain/development/llvm-optimize/archive/task241/local/e5/L3b-fixed.accel: PT_PHDR p_vaddr 0x40

[PHDR 证据](../../tools/bolt/results/task241/L3b-phdr.json)

同一重放工具使用发布参数可逐字节重现 L3。 [对照摘要](../../tools/bolt/results/task241/same-tool-control.json)

优先完成 L3b 和 L4/L5 的正式测量。使用 Google 训练输入的 L3c 尚未运行。

## E3b 与阶段记录

| 阶段 | 状态 | 秒数 |
| --- | --- | ---: |
| e5 | PASS | 98.4 |
| e5-chromium | RUNNING | 0.0 |
| object-check | PASS | 321.8 |

L3b 与 L3 的对象文件核对为 PASS，检查了 70 个 TU。 [逐项摘要](../../tools/bolt/results/task241/L3b-objects.json)

推荐候选必须先通过门禁且 Tizen 177 TU 的回退不超过 1%。达到条件后再刷新 T/D 两对 profile、复验产品门禁、运行 QB 并提交新 llvm 变更。本次实验和构建均留在本地。
