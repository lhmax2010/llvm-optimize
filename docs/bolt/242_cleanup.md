# 242 工作区深度清理

目录和缓存清理前 /home 可用 93,697,658,880 B，该阶段结束后可用 139,673,964,544 B，增加 45,976,305,664 B。重复 Git 文件核对仍在运行。该阶段结束后复核了 3,222 项保留资产，SHA256 均一致。

## 保护范围

L3b 基准使用的编译器、加载器、标准库、177/30 个 Tizen TU 和 40 个 Chromium TU 全部受保护。L4、L5 使用的固定 LLVM 源、构建与 ARM sysroot、23 个 Tizen 训练输入、15 个 E3 Chromium 输入、新增语料与逐阶段产物均受保护。汇总读取 240、241 的阶段收据和基准数据。整包对比保留固定 GN 配置、236 的原始 Chromium 日志及候选提交对象。

同时保留发布的 T/D profile、源清单和收据、技能与测试夹具、维护文档、qemu-accel 补丁和两版 patchelf。旧 LLVM 主源码检出仍含本地修改。它和已注册证据工作树按 Git 跟踪文件保护。168 原私有 V0/V1/V2 路径已不存在，相关旧下载缓存单列。 [路径和逐文件保护清单](../../tools/bolt/results/task242/protected-paths.tsv)

## 清理计划与结果

删除使用 idle I/O、nice 19，并固定在一个 E 核。每项前核查路径、设备、inode、挂载点和打开的路径。241 当前轮次的进程按原计划退出，随后清理与测量通过同一文件锁互斥。重复 pack 和索引先执行仓库 fsck 并核对两份 SHA256，再通过硬链接合并同内容副本。 [完整删除计划](../../tools/bolt/results/task242/delete-plan.json) · [重复文件计划](../../tools/bolt/results/task242/pack-plan.json)

计划盘点大小 72,519,016,448 B，重复文件盘点大小 8,994,213,888 B。存在硬链接的文件可能低于盘点大小，最终以 df 为准。

旧对照缓存涉及 Base-Dev 20261127.025007、Base-Dev 20261030.061217、Toolchain 20261127.122133 和 QB 1232862、1232863、1240309。当前实验用 Base-Dev 20261214.053025 的私有根和 241 所用 ARM 训练 sysroot 保留。

| 路径 | 盘点占用 B | 状态 | 当项 df 增量 B |
| --- | ---: | --- | ---: |
| `temp/keep-baselines/bolt-v4-20261022-cache-release/task119/baseline-products` | 8,930,754,560 | removed | 8,930,078,720 |
| `temp/keep-baselines/bolt-v4-20261022-cache-release/task119/revised-products` | 8,930,746,368 | removed | 8,928,849,920 |
| `temp/keep-baselines/qb-1232862-1232863` | 8,263,417,856 | removed | 8,261,459,968 |
| `archive/task230/local/T-B0/gbs-root/local/BUILD-ROOTS` | 4,471,619,584 | partial or permissions | 488,611,840 |
| `archive/task230/local/T-B1/gbs-root/local/BUILD-ROOTS` | 4,188,065,792 | partial or permissions | 488,611,840 |
| `archive/task231/local/elf` | 3,038,257,152 | removed | 3,037,818,880 |
| `archive/task230/local/T-B0/gbs-root/local/repos` | 2,642,698,240 | removed | 448,532,480 |
| `archive/task232/local/gbs/root/local/BUILD-ROOTS` | 2,544,885,760 | partial or permissions | 45,056 |
| `archive/task228/local/only-bolt/gbs-root/local/BUILD-ROOTS` | 2,476,417,024 | partial or permissions | 488,247,296 |
| `archive/task228/local/unoptimized/gbs-root/local/BUILD-ROOTS` | 2,472,824,832 | partial or permissions | 488,124,416 |
| `archive/task230/local/T-B1/gbs-root/local/repos` | 2,375,331,840 | removed | 465,219,584 |
| `archive/task230/local/T-B0/artifacts` | 2,193,485,824 | removed | 1,339,555,840 |
| `archive/task230/local/T-B1/artifacts` | 1,909,932,032 | removed | 1,052,643,328 |
| `temp/keep-baselines/bolt-v4-20261022-cache-release/task119/preserved-before-delete` | 1,819,492,352 | removed | 1,819,025,408 |
| `archive/task133-n-20261118/G-config` | 1,466,966,016 | removed | 1,466,593,280 |
| `archive/task230/local/packages/build/gbs-root/local/BUILD-ROOTS` | 1,346,768,896 | partial or permissions | 143,564,800 |
| `archive/task214/native-server-fixture/projects` | 1,287,159,808 | removed | 1,757,184 |
| `archive/task215/native-dryrun/projects` | 1,287,159,808 | removed | 1,286,135,808 |
| `archive/task232/local/gbs/root/local/repos` | 817,778,688 | removed | 817,774,592 |
| `temp/keep-baselines/qb-1240309` | 792,612,864 | removed | 792,612,864 |
| `archive/task228/local/only-bolt/gbs-root/local/repos` | 686,571,520 | removed | 465,199,104 |
| `archive/task228/local/unoptimized/gbs-root/local/repos` | 666,853,376 | removed | 449,052,672 |
| `archive/task233/local/base/tizen-base-toolchain_20261214.053108/elf` | 664,178,688 | removed | 664,174,592 |
| `archive/task228/local/only-bolt/gbs-root/local/sources` | 488,574,976 | removed | 16,384 |
| `archive/task228/local/unoptimized/gbs-root/local/sources` | 488,574,976 | removed | 16,384 |
| `archive/task230/local/T-B0/gbs-root/local/sources` | 488,574,976 | removed | 16,384 |
| `archive/task230/local/T-B1/gbs-root/local/sources` | 488,574,976 | removed | 16,384 |
| `archive/task228/local/only-bolt/export` | 488,562,688 | removed | 488,558,592 |
| `archive/task228/local/unoptimized/export` | 488,562,688 | removed | 4,096 |
| `archive/task230/local/T-B0/export` | 488,562,688 | removed | 4,096 |
| `archive/task230/local/T-B1/export` | 488,562,688 | removed | 488,562,688 |
| `archive/task232/local/gbs/root/local/cache` | 414,261,248 | removed | 414,261,248 |
| `archive/task229/local/compilers/B1` | 330,137,600 | removed | 330,133,504 |
| `archive/task229/local/compilers/B0` | 317,714,432 | removed | 317,710,336 |
| `archive/task231/local/browser` | 317,661,184 | removed | 317,644,800 |
| `archive/task228/local/only-bolt/fixed-repo` | 296,128,512 | removed | 495,616 |
| `archive/task228/local/unoptimized/fixed-repo` | 296,128,512 | removed | 495,616 |
| `archive/task232/local/replay/T-after-B3-clang-22` | 222,957,568 | removed | 222,957,568 |
| `archive/task232/local/replay/D-fixed-QB-B3-clang-22` | 221,392,896 | removed | 221,392,896 |
| `archive/task228/local/only-bolt/artifacts` | 221,376,512 | removed | 221,376,512 |

已删除 62 项，硬链接合并 0 项。
[逐项删除记录](../../tools/bolt/results/task242/deleted.jsonl) · [Git 合并结果](../../tools/bolt/results/task242/pack-results.json) · [保留前](../../tools/bolt/results/task242/preserved-before.json) · [目录清理后](../../tools/bolt/results/task242/preserved-after-direct.json)

## Chromium 主目标的磁盘准入

峰值预算为 88 GiB，另加 40 GiB 看门狗空间，合计 137,438,953,472 B。工作预算含 10 GiB 源码检出、52 GiB 对象与生成文件、17 GiB ThinLTO 与链接暂存、9 GiB 余量。236 的完整 x86_64 图完成了 40,977 个 .o 步骤，E3 留存的 15 个 Chromium 输入所产对象最大约 1.31 MB。两项相乘约为 50 GiB，用来估算同一源码主目标的对象空间。
基准阶段结束后按实测可用空间准入。两个变体都使用 symbol_level=0，构建 chrome_tizen 及其依赖，提取 Ninja 计时后清理各自的 out。 [241 报告](241_parity2.md)
