# 241 Chromium 剩余差距与 Tizen 回退

当前满足 Tizen +1% 限制且 Chromium 最接近 G 的候选为 L3b。 Chromium 单核和 Tizen 177 TU 的配对 CPU 比值及 Clang 体积为L0 对 G 1.0841，对 L0 1.0000，221,382,048 B；L3 对 G 1.0423，对 L0 1.0143，223,987,376 B；L3b 对 G 1.0252，对 L0 0.9756，129,980,760 B；L4 对 G 1.0415，对 L0 0.9932，221,167,496 B；L4b 对 G 1.0339，对 L0 0.9731，127,907,344 B；L5 对 G 1.0412，对 L0 0.9928，223,970,728 B；L5b 对 G 1.0327，对 L0 0.9750，129,992,248 B。

240 的单核 Chromium L3/G 为 1.0423，L3/L0 为 0.9615，Tizen 177 TU 的 L3/L0 为 1.014。续用 229 的 3% CPU、5% 墙钟和 10% P 核空闲忙碌比例准入。观察到选定核的 glibc 探测则重新等待。

## 磁盘

清理前可用 92,926,291,968 B，清理后 94,866,694,144 B，差值 1,940,402,176 B。只清理 240 的 G1 和两棵 Clang 构建目录。清理前通过摘要固定了 L0、L3、G、L3 的 BOLT 前 ELF、原始 profdata、fdata 和清单。收据、基准输入与 240 的 E3 证据仍在原处。暂停了 240 自己的整包磁盘等待单元，保证单重任务。 [清理](../../tools/bolt/results/task241/cleanup.json) · [保留资产](../../tools/bolt/results/task241/preserved.json)

E5 预计追加不超过 4 GiB。E3b 逐阶段按 34 GiB 语料、50 GiB LLVM 工作空间安排，跨阶段回收。精简 Chromium 构建估计峰值为 88 GiB，另保留 40 GiB 看门狗空间，总准入 137,438,953,472 B。当前可用 126,214,766,592 B，离准入线差 11,224,186,880 B。 [续清理记录](242_cleanup.md)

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
| object-check | PASS | 321.8 |
| e5-chromium | PASS | 1892.9 |
| e5-tizen30 | PASS | 2257.9 |
| e5-tizen177 | PASS | 3750.3 |
| e5-score | PASS | 4.6 |
| chromium-training-40 | PASS | 1230.8 |
| e3b-g1 | PASS | 929.5 |
| L4-g2-g3 | PASS | 426.4 |
| L4-g4-g5 | PASS | 1075.3 |
| L4-g6-g7 | PASS | 645.0 |
| L4-E5 | PASS | 57.0 |
| L4-chromium-single | PASS | 1778.7 |
| L4-chromium-dual | PASS | 1816.0 |
| L4-tizen30 | PASS | 1185.6 |
| L4-tizen177 | PASS | 788.7 |
| L4-score | PASS | 4.7 |
| L4b-chromium-single | PASS | 1766.7 |
| L4b-chromium-dual | PASS | 1812.2 |
| L4b-tizen30 | PASS | 1184.2 |
| L4b-tizen177 | PASS | 784.2 |
| L4b-score | PASS | 4.4 |
| L5-g2-g3 | PASS | 597.0 |
| L5-g4-g5 | PASS | 1112.0 |
| L5-g6-g7 | PASS | 886.1 |
| L5-E5 | PASS | 58.3 |
| L5-chromium-single | PASS | 1778.5 |
| L5-chromium-dual | PASS | 1816.0 |
| L5-tizen30 | PASS | 1185.8 |
| L5-tizen177 | PASS | 789.4 |
| L5-score | PASS | 5.1 |
| L5b-chromium-single | PASS | 3702.4 |
| L5b-chromium-dual | PASS | 1812.7 |
| L5b-tizen30 | PASS | 1185.5 |
| L5b-tizen177 | PASS | 784.5 |
| L5b-score | PASS | 5.1 |

| 变体 | Chromium 单核对 G | Chromium 双核对 G | Tizen 30 对 L0 | Tizen 177 对 L0 | Clang 字节数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| L0 | 1.0841 | 1.0802 | 1.0000 | 1.0000 | 221,382,048 |
| L3 | 1.0423 | 1.0402 | 1.0018 | 1.0143 | 223,987,376 |
| L3b | 1.0252 | 未测 | 0.9926 | 0.9756 | 129,980,760 |
| L4 | 1.0415 | 未测 | 1.0002 | 0.9932 | 221,167,496 |
| L4b | 1.0339 | 未测 | 0.9940 | 0.9731 | 127,907,344 |
| L5 | 1.0412 | 未测 | 1.0001 | 0.9928 | 223,970,728 |
| L5b | 1.0327 | 未测 | 0.9925 | 0.9750 | 129,992,248 |

 [配对比值与置信区间](../../tools/bolt/results/task241/benchmark-scores.json)

| 测试集 | 配对 CPU 比值 | 几何平均 | 95% CI |
| --- | --- | ---: | --- |
| chromium-single | L3b/G | 1.0252 | [1.0202, 1.0297] |
| chromium-single | L3b/L3 | 0.9849 | [0.9829, 0.9869] |
| tizen177 | L3b/L0 | 0.9756 | [0.9718, 0.9793] |
| tizen177 | L3b/L3 | 0.9859 | [0.9835, 0.9882] |
| tizen30 | L3b/L0 | 0.9926 | [0.9910, 0.9943] |
| tizen30 | L3b/L3 | 0.9941 | [0.9928, 0.9954] |
| chromium-multi | L4/G | 1.0401 | [1.0359, 1.0435] |
| chromium-multi | L4/L3 | 1.0003 | [0.9996, 1.0010] |
| chromium-single | L4/G | 1.0415 | [1.0374, 1.0449] |
| chromium-single | L4/L3 | 1.0014 | [1.0006, 1.0022] |
| tizen177 | L4/L0 | 0.9932 | [0.9907, 0.9957] |
| tizen177 | L4/L3 | 1.0047 | [1.0031, 1.0064] |
| tizen30 | L4/L0 | 1.0002 | [0.9985, 1.0020] |
| tizen30 | L4/L3 | 1.0026 | [1.0019, 1.0033] |
| chromium-multi | L4b/G | 1.0328 | [1.0286, 1.0363] |
| chromium-multi | L4b/L3 | 0.9932 | [0.9920, 0.9940] |
| chromium-single | L4b/G | 1.0339 | [1.0298, 1.0374] |
| chromium-single | L4b/L3 | 0.9935 | [0.9928, 0.9942] |
| tizen177 | L4b/L0 | 0.9731 | [0.9691, 0.9771] |
| tizen177 | L4b/L3 | 0.9843 | [0.9819, 0.9864] |
| tizen30 | L4b/L0 | 0.9940 | [0.9924, 0.9957] |
| tizen30 | L4b/L3 | 0.9967 | [0.9962, 0.9972] |
| chromium-multi | L5/G | 1.0395 | [1.0355, 1.0425] |
| chromium-multi | L5/L3 | 1.0005 | [1.0001, 1.0010] |
| chromium-single | L5/G | 1.0412 | [1.0368, 1.0444] |
| chromium-single | L5/L3 | 1.0011 | [1.0003, 1.0018] |
| tizen177 | L5/L0 | 0.9928 | [0.9905, 0.9948] |
| tizen177 | L5/L3 | 1.0067 | [1.0050, 1.0085] |
| tizen30 | L5/L0 | 1.0001 | [0.9986, 1.0015] |
| tizen30 | L5/L3 | 1.0030 | [1.0021, 1.0040] |
| chromium-multi | L5b/G | 1.0308 | [1.0267, 1.0341] |
| chromium-multi | L5b/L3 | 0.9923 | [0.9916, 0.9928] |
| chromium-single | L5b/G | 1.0327 | [1.0290, 1.0358] |
| chromium-single | L5b/L3 | 0.9912 | [0.9900, 0.9921] |
| tizen177 | L5b/L0 | 0.9750 | [0.9712, 0.9786] |
| tizen177 | L5b/L3 | 0.9886 | [0.9863, 0.9907] |
| tizen30 | L5b/L0 | 0.9925 | [0.9908, 0.9941] |
| tizen30 | L5b/L3 | 0.9958 | [0.9953, 0.9964] |

推荐 L3b。相对发布训练流程使用 23 个 Tizen TU 与 15 个 Chromium TU。命令使用 hfsort+、icf=1 和 use-gnu-stack。当前 BOLT 把 hfsort+ 解析为 cdsort。 [选项复核](243_bolt_ablation.md)保留资源限额及 stale 门禁。

精简构建准入需要 137,438,953,472 B，实测 126,214,836,224 B，仍差 11,224,117,248 B。

Chromium 整包对比采用同一 Base-Dev 私有根和 QB 的 GN 参数。两个变体都加 `symbol_level=0`，只请求 `chrome_tizen` 主目标及其依赖，省去其他独立目标、RPM 打包及 debuginfo 处理。结果对应编译与链接阶段。

L4 用 23 个 Tizen 输入和 40 个 Chromium 输入。L5 将每个 Tizen 输入重复一次，使每个输入权重翻倍，同时维持语料、参数和顺序可追溯。E5 已缩小产品体积，两组均保留发布参数对照并测 E5 参数版本。 [实验策略](../../tools/bolt/results/task241/E3b-policy.json)

L3b 与 L3 的对象文件核对为 PASS，检查了 70 个 TU。 [逐项摘要](../../tools/bolt/results/task241/L3b-objects.json)

推荐候选必须先通过门禁且 Tizen 177 TU 的回退不超过 1%。达到条件后再刷新 T/D 两对 profile、复验产品门禁、运行 QB 并提交新 llvm 变更。本次实验和构建均留在本地。

## Chromium 完整编译

G 与主候选 B 使用同一 Base-Dev 私有根以及同一组 QB GN 参数。两组都从空输出目录重新运行 GN，构建 QB 的完整目标集合并明确请求三个链接产物。使用 `symbol_level=0`，省去 RPM 和 debuginfo。B 使用发布参数加 icf=1。Tizen 侧仍用私有根中的 lld。

此前 **B/G 1.0885 无效**。G 与 B 都只完成四个对象，且缺少 libchromium-impl.so。该轮不参与完整构建的比较。新一轮要求 COMPILE_O 与 QB 1260642 的 40,977 相差不超过 2%，并由 Ninja 实际生成 libchromium-impl.so、libchromium-ewk.so 和 chrome_tizen。
干净图预检 full-clean-graph-B-graph.json：预计 40,775 个对象。
干净图预检 full-clean-graph-G-graph.json：预计 40,775 个对象。
当前可用 293,218,836,480 B。准入需要 137,438,953,472 B，含 88 GiB 峰值估计和 40 GiB 看门狗余量。
内存上限采用 min(MemAvailable − 4 GiB, 20 GiB)，禁止交换。本次采样为 18,800,459,776 B，可用 Ninja 并行数为 6。
当前配对使用 -j6。所有正式对比仅采用当前并行数的同组结果。
此前第 1 组使用 -j6，已换组。Old main-target run compiled four objects and omitted libchromium-impl.so。
Chromium 排在 E6 之后。校准未通过后 15 分钟复测。
已从本地对象库恢复两个 235 原始提交。旧浅克隆只带入当前 HEAD 可达的对象，导致切换到计时提交失败。两份历史 diff 和 27 项 spec 展开均与留档一致。 [源码恢复记录](../../tools/bolt/results/task245/chromium-source-recovery.json)
一次校准因调度器文件名遮蔽 Python 标准库 queue 而退出。已更名为 dispatch245.py 并保留原日志。该次校准未运行 Ninja。
chromium-p01j6-01-G 旧结果无效。Old main-target run compiled four objects and omitted libchromium-impl.so
chromium-p01j6-02-B 旧结果无效。Old main-target run compiled four objects and omitted libchromium-impl.so

[计时原文与准入记录](../../tools/bolt/results/task245/)
