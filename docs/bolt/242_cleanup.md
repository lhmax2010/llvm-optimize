# 242 工作区深度清理

清理前 /home 可用 93,697,658,880 B。登记 68 项可删内容和 9 对重复 Git 文件。当前 Chromium 正式基准结束后开始删除。

## 保护范围

L3b 基准使用的编译器、加载器、标准库、177/30 个 Tizen TU 和 40 个 Chromium TU 全部受保护。L4、L5 使用的固定 LLVM 源、构建与 ARM sysroot、23 个 Tizen 训练输入、15 个 E3 Chromium 输入、新增语料与逐阶段产物均受保护。汇总读取 240、241 的阶段收据和基准数据。整包对比保留固定 GN 配置、236 的原始 Chromium 日志及候选提交对象。

同时保留发布的 T/D profile、源清单和收据、技能与测试夹具、维护文档、qemu-accel 补丁和两版 patchelf。旧 LLVM 主源码检出仍含本地修改。它和已注册证据工作树按 Git 跟踪文件保护。168 原私有 V0/V1/V2 路径已不存在，相关旧下载缓存单列。 [路径和逐文件保护清单](../../tools/bolt/results/task242/protected-paths.tsv)

## 清理计划与结果

删除使用 idle I/O、nice 19，并固定在一个 E 核。每项前核查路径、设备、inode、挂载点和打开的路径。241 当前轮次的进程按原计划退出，随后清理与测量通过同一文件锁互斥。重复 pack 和索引先执行仓库 fsck 并核对两份 SHA256，再通过硬链接合并同内容副本。 [完整删除计划](../../tools/bolt/results/task242/delete-plan.json) · [重复文件计划](../../tools/bolt/results/task242/pack-plan.json)

计划盘点大小 72,519,016,448 B，重复文件盘点大小 8,994,213,888 B。存在硬链接的文件可能低于盘点大小，最终以 df 为准。

| 路径 | 盘点占用 B | 状态 | 当项 df 增量 B |
| --- | ---: | --- | ---: |
| `temp/keep-baselines/bolt-v4-20261022-cache-release/task119/baseline-products` | 8,930,754,560 | 已登记 | 待执行 |
| `temp/keep-baselines/bolt-v4-20261022-cache-release/task119/revised-products` | 8,930,746,368 | 已登记 | 待执行 |
| `temp/keep-baselines/qb-1232862-1232863` | 8,263,417,856 | 已登记 | 待执行 |
| `archive/task230/local/T-B0/gbs-root/local/BUILD-ROOTS` | 4,471,619,584 | 已登记 | 待执行 |
| `archive/task230/local/T-B1/gbs-root/local/BUILD-ROOTS` | 4,188,065,792 | 已登记 | 待执行 |
| `archive/task231/local/elf` | 3,038,257,152 | 已登记 | 待执行 |
| `archive/task230/local/T-B0/gbs-root/local/repos` | 2,642,698,240 | 已登记 | 待执行 |
| `archive/task232/local/gbs/root/local/BUILD-ROOTS` | 2,544,885,760 | 已登记 | 待执行 |
| `archive/task228/local/only-bolt/gbs-root/local/BUILD-ROOTS` | 2,476,417,024 | 已登记 | 待执行 |
| `archive/task228/local/unoptimized/gbs-root/local/BUILD-ROOTS` | 2,472,824,832 | 已登记 | 待执行 |
| `archive/task230/local/T-B1/gbs-root/local/repos` | 2,375,331,840 | 已登记 | 待执行 |
| `archive/task230/local/T-B0/artifacts` | 2,193,485,824 | 已登记 | 待执行 |
| `archive/task230/local/T-B1/artifacts` | 1,909,932,032 | 已登记 | 待执行 |
| `temp/keep-baselines/bolt-v4-20261022-cache-release/task119/preserved-before-delete` | 1,819,492,352 | 已登记 | 待执行 |
| `archive/task133-n-20261118/G-config` | 1,466,966,016 | 已登记 | 待执行 |
| `archive/task230/local/packages/build/gbs-root/local/BUILD-ROOTS` | 1,346,768,896 | 已登记 | 待执行 |
| `archive/task214/native-server-fixture/projects` | 1,287,159,808 | 已登记 | 待执行 |
| `archive/task215/native-dryrun/projects` | 1,287,159,808 | 已登记 | 待执行 |
| `archive/task232/local/gbs/root/local/repos` | 817,778,688 | 已登记 | 待执行 |
| `temp/keep-baselines/qb-1240309` | 792,612,864 | 已登记 | 待执行 |
| `archive/task228/local/only-bolt/gbs-root/local/repos` | 686,571,520 | 已登记 | 待执行 |
| `archive/task228/local/unoptimized/gbs-root/local/repos` | 666,853,376 | 已登记 | 待执行 |
| `archive/task233/local/base/tizen-base-toolchain_20261214.053108/elf` | 664,178,688 | 已登记 | 待执行 |
| `archive/task228/local/only-bolt/gbs-root/local/sources` | 488,574,976 | 已登记 | 待执行 |
| `archive/task228/local/unoptimized/gbs-root/local/sources` | 488,574,976 | 已登记 | 待执行 |
| `archive/task230/local/T-B0/gbs-root/local/sources` | 488,574,976 | 已登记 | 待执行 |
| `archive/task230/local/T-B1/gbs-root/local/sources` | 488,574,976 | 已登记 | 待执行 |
| `archive/task228/local/only-bolt/export` | 488,562,688 | 已登记 | 待执行 |
| `archive/task228/local/unoptimized/export` | 488,562,688 | 已登记 | 待执行 |
| `archive/task230/local/T-B0/export` | 488,562,688 | 已登记 | 待执行 |
| `archive/task230/local/T-B1/export` | 488,562,688 | 已登记 | 待执行 |
| `archive/task232/local/gbs/root/local/cache` | 414,261,248 | 已登记 | 待执行 |
| `archive/task229/local/compilers/B1` | 330,137,600 | 已登记 | 待执行 |
| `archive/task229/local/compilers/B0` | 317,714,432 | 已登记 | 待执行 |
| `archive/task231/local/browser` | 317,661,184 | 已登记 | 待执行 |
| `archive/task228/local/only-bolt/fixed-repo` | 296,128,512 | 已登记 | 待执行 |
| `archive/task228/local/unoptimized/fixed-repo` | 296,128,512 | 已登记 | 待执行 |
| `archive/task232/local/replay/T-after-B3-clang-22` | 222,957,568 | 已登记 | 待执行 |
| `archive/task232/local/replay/D-fixed-QB-B3-clang-22` | 221,392,896 | 已登记 | 待执行 |
| `archive/task228/local/only-bolt/artifacts` | 221,376,512 | 已登记 | 待执行 |

## Chromium 主目标的磁盘准入

峰值预算为 88 GiB，另加 40 GiB 看门狗空间，合计 137,438,953,472 B。工作预算含 10 GiB 源码检出、52 GiB 对象与生成文件、17 GiB ThinLTO 与链接暂存、9 GiB 余量。基准阶段结束后按实测可用空间准入。两个变体都使用 symbol_level=0，构建 chrome_tizen 及其依赖，提取 Ninja 计时后清理各自的 out。 [241 报告](241_parity2.md)
