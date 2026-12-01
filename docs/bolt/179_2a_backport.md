# 179-2a · Tizen patchelf 0.16.1 回移植

本地提交 `b1c58fda32e2dd9f493b0a2c1fd9ba1b762a560e` 将三个上游提交的修复带入 Tizen `tizen_base` `c3c65fdd0e57a845cdef3b0c6dc74c5288130aa4`。源码树 `baddcfc624908e0349c1c8d43967f9afb5d04e58`。复跑的回移植版测试通过 **51/51**，原版对照 **48/48**。对 QB 1244197 的原始 clang 执行加速包的 `--set-interpreter` 后，`PT_PHDR` 与覆盖程序头表的 `PT_LOAD` 一致，`clang --version` 返回 0。 [完整补丁](../../tools/bolt/results/task179-2a/backport.patch) · [clang 针对性回归](../../tools/bolt/results/task179-2a/clang-smoke.json)

## 回移植范围和逐项对照

Tizen 当前通过源码树直接维护修复，`packaging/patchelf.spec` 无 Patch 条目。本地提交采用直接修改源码和测试的方式，沿用 0.16.1 和原 spec。工作区已有的回移植源码树通过核对后用于最终提交，重新生成提交说明及 Change-Id，并用最终提交复跑。回移植补丁对干净的 Tizen 基底通过 `git apply --check`。 [179-1 调查](179_1_upstream_fix.md) · [提交身份](../../tools/bolt/results/task179-2a/commit.txt)

| 对照项 | 上游原文或做法 | 回移植与分类 |
| --- | --- | --- |
| `43b75fb` 程序头表放置 | `rewriteSectionsLibrary()` 在碰撞时 `rewriteHeaders(lastSegAddr)`，否则保留原表。上游总将节头表放到尾部 | 同样保留有效或迁移后的程序头表，并用目标 `LOAD` 的映射计算地址。保留 0.16.1 原本可正确映射的前置布局，只有节头表与前一决策保留的程序头表重叠时才迁移。单独验证扩张后的**整张表**由某个 `LOAD` 覆盖。属于 0.16.1 布局适配。 [上游原文](../../tools/bolt/results/task179-2a/upstream-43b75fb.patch) |
| `43b75fb` helper 与追加区 | 将 `haveReplacedSection` 改名为 `hasReplacedSection`，新增 `canReplaceSection`，使用 `alignStartPage` 和最后一段复用 | 保留旧 helper 名，在碰撞扫描中内联等效的 `.interp`、`SHT_PROGBITS` 判断，减少头文件变化。沿用 `getPageSize()` 以及 0.16.1 的 PIE 追加地址规则，适配邻接且可写的末段复用，在 `back()` 前检查非空。 |
| `43b75fb` 非 PIE 路径 | 在 `rewriteSectionsExecutable()` 中将扩大覆盖头表的 `LOAD` 移到拆段之后的公共路径，`shiftFile()` 部分只改注释 | 在旧路径引入同一覆盖检查，扩大 `p_filesz` 时保留原有、更大的 `p_memsz`。沿用 0.16.1 的节头处理和 `BUGS` 的旧内核说明。`shiftFile()` 沿用旧实现与旧注释。 |
| `052b1f0` 碰撞窗口 | `phtEnd = e_phoff + phtSize`，遍历节头位置 | 使用最终选定的 `phtOffset`，按 `offset - phtOffset` 比较。后置表用半开窗口。前置表保留旧版对恰在窗口上界的可移动节的处理，以保持原有输出布局。 [上游原文](../../tools/bolt/results/task179-2a/upstream-052b1f0.patch) |
| `212d328` 乱序节头 | 将两个 `if (shOff >= phtEnd) break` 改为 `continue` | 同样扫描全部节头。先收集能移动的节，确定可以原位扩展后才修改状态。跳过无文件内容的 `SHT_NOBITS`。 [上游原文](../../tools/bolt/results/task179-2a/upstream-212d328.patch) |
| `43b75fb` 既有上游测试 | 4 KiB RPATH、重复重写最多增加 3 个 `LOAD`、短首段执行两轮 RPATH 重写 | 三项测试预期原样保留。增长脚本适配旧引号写法。0.16.1 缺少后两个脚本和短首段二进制夹具，增加对应文件与 Automake 注册。短首段测试识别 Linux 的 `x86_64` 和 `amd64` 两种 `uname`。 |
| `052b1f0` 的对应测试 | `8d596de` 添加 `pht-collision.c`、`.ld`、`.sh` 和测试注册 | 三个测试文件取自该上游提交，适配 0.16.1 的 `Makefile.am`。属于测试依赖。 [上游测试原文](../../tools/bolt/results/task179-2a/upstream-8d596de.patch) |

生产代码沿用 0.16.1 的段对齐、写回和 `shiftFile()` 接口，因此无需整批引入 `d925e8c`、`65cdee9`、`9f1c0af`、`0e33894`。其中 `d925e8c` 的末段复用和 `65cdee9` 的覆盖检查是 `43b75fb` 所依赖的行为，已经局部适配。`8d596de` 和缺失的测试夹具是额外引入的测试依赖。原始补丁和本地补丁均已归档。逐行表的同文行按文本匹配，重复文本可能对应多个行号，语义对应以上表为准。 [逐行对照](../../tools/bolt/results/task179-2a/upstream-line-map.tsv)

| 文件 | 新增 | 删除 |
| --- | ---: | ---: |
| `src/patchelf.cc` | 110 | 41 |
| `tests/Makefile.am` | 7 | 3 |
| `tests/grow-file.sh` | 9 | 8 |
| `tests/pht-collision.c` | 8 | 0 |
| `tests/pht-collision.ld` | 4 | 0 |
| `tests/pht-collision.sh` | 63 | 0 |
| `tests/repeated-updates.sh` | 40 | 0 |
| `tests/short-first-segment.sh` | 38 | 0 |
| `tests/short-first-segment.gz` | 170,253 B | 0 |
| 合计 | 279 行及 1 个二进制夹具 | 52 行 |

## 测试

在 x86_64 宿主用两份新导出的源码执行 Autotools 的 `make -j2 check`，复用工作区里已生成的构建系统模板。48 项原版测试全部通过。回移植版的 51 项全部通过，零跳过、零失败，包含 `grow-file.sh`、`repeated-updates.sh`、`short-first-segment.sh` 和 `pht-collision.sh`。 [原版套件日志](../../tools/bolt/results/task179-2a/host-base.txt) · [回移植版套件日志](../../tools/bolt/results/task179-2a/host-patched.txt)

老 `grow-file.sh` 从管道读取随机数据，实际读到的大小不稳定。对此前出现的失败，用同一输入 ELF 和固定 40,000,000 B RPATH 单独复验，原版与回移植版均成功写出文件，启动时均收到 `SIGSEGV`。回移植采用上游的确定性 4 KiB 测试。 [固定 40 MB 对照](../../tools/bolt/results/task179-2a/growth-control.json) · [原版脚本复跑](../../tools/bolt/results/task179-2a/legacy-grow-base.txt)

## 三架构 GBS 构建与清理

使用已有 Tizen-Base-Toolchain 冻结快照 `tizen-base-toolchain_20261030.061318`，为最终提交开独立构建根，三架构串行，GBS `--threads 1`，`_smp_mflags -j2`。沿用 spec 的 `%check` 设置，完整套件另在 x86_64 宿主运行。 [构建命令](../../tools/bolt/results/task179-2a/run-gbs.sh.txt) · [GBS 配置](../../tools/bolt/results/task179-2a/gbs.conf.txt)

| 架构 | GBS 结果 | 时间（PST） | 二进制 RPM |
| --- | --- | --- | --- |
| x86_64 | PASS，退出 0 | 04:42:17–04:43:20 | `patchelf-0.16.1-0.x86_64.rpm` |
| aarch64 | PASS，退出 0 | 04:43:20–04:44:57 | `patchelf-0.16.1-0.aarch64.rpm` |
| armv7l | PASS，退出 0 | 04:44:57–04:46:29 | `patchelf-0.16.1-0.armv7l.rpm` |

三个二进制 RPM 的 ELF machine 都与目标相符。三个 SRPM 的关键源码和测试资源逐字节匹配最终 Git 提交，二进制 RPM、调试 RPM 和 SRPM 的 VCS 字段均指向同一提交。 [构建状态](../../tools/bolt/results/task179-2a/gbs-status.txt) · [RPM 路径、SHA256 和内容核对](../../tools/bolt/results/task179-2a/rpms.json)

构建结束后清空本次三个 GBS chroot，各只留一个空目录，并移除本次缓存、宿主测试树和临时 ELF。保留 RPM、日志和本地源码。可读取的 chroot 占用合计由 3,632,791,552 B 降至 12,288 B。清理先修正宿主 `chroot` 路径，再移除 Toybox `find` 不支持的 `-P`。最终用默认的物理遍历及 `-xdev` 在三个构建根中清理，退出码均为 0。 [第一次记录](../../tools/bolt/results/task179-2a/cleanup-first.json) · [第二次记录](../../tools/bolt/results/task179-2a/cleanup-second.json) · [最终清理结果](../../tools/bolt/results/task179-2a/cleanup.json)

## 本地提交

作者和提交者均为 `Hao Lin <hao.lin@samsung.com>`，`Change-Id: I30f37b4fcd4e54aa9fe57dfa5cb262a3316f2894`。英文说明 ASCII 和禁用词门禁均零命中。 [提交说明全文](../../tools/bolt/results/task179-2a/commit-message.txt) · [门禁结果](../../tools/bolt/results/task179-2a/external-text.txt)
