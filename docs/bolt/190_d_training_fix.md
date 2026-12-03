# 190 · Base-Dev 训练修复与成对 profile

<!-- summary -->
**G4-D STOP。** 成对 D profile 尚未推送。下面保留阶段首错及测量值。
<!-- /summary -->

## 失败单元

`llvm-opt-task187-qb-login.service` 是 187 的 QB 专用浏览器。2026-12-02 19:50:37 PST 主进程以 `status=9/KILL` 退出，单元结果为 `signal`。日志未标识信号发送者。187 的 QB 观察已经归档，该单元已无后续依赖。已对这个准确的单元名执行 `reset-failed`，复核为 `not-found / inactive`。 [journal 尾部原文](../../tools/bolt/results/task190/failed-qb-login.txt)

## 原因与修复

187 的 G2-D 首错为 `A.cpp:2:10: fatal error: 'algorithm' file not found`。T 的历史 G2 收据显示 x86_64 插桩 clang 用 G1 保存的 ELF 加载器在宿主命名空间启动，ARM/AArch64 头文件分别由其目标 `--sysroot` 提供。`-resource-dir` 指向保留的 clang 22 资源目录，两次训练都没有额外的 `-isystem` 参数。T 的目标 sysroot 原路径在 W/B 之外，现有收据没有目标 GCC RPM 的 version-release。 [187 首错](187_night.md) · [23 项完整 T/D argv、cwd 与 diff](../../tools/bolt/results/task190/training-argv.json)

G1-D 的 x86_64 根已安装 `gcc-c++-14.2.0-1.14` 和 `libstdc++-devel-14.2.0-1.14`。第一个训练命令的 target 为 armv7l，因此头文件搜索使用独立的 ARM sysroot。187 在两个目标 sysroot 中都只解出了 gcc、gcc-c++、glibc-devel 和 linux-glibc-devel；目标期望的 `include/c++/algorithm` 由独立的 `libstdc++-devel` 包提供。 [G1-D RPM 清单](../../tools/bolt/results/task187/G1-D-bootstrap-rpms.tsv)

在 190 的私有 sysroot 中补入同一 Base-Dev 快照的 armv7l `libstdc++-devel-14.2.0-1.14`、aarch64 `libstdc++-devel-14.2.0-1.13`。`algorithm` 分别位于目标 `usr/lib/gcc/.../include/c++/` 和 `usr/lib64/gcc/.../include/c++/`。G1-D 插桩 clang 的 SHA256 与 187 收据一致。23 个输入均逐个核对原获准 SHA256，编译选项中只替换 `--sysroot` 的路径。A.cpp 单独编译产生 760 B 的对象和 32,385,376 B 的非空 profraw。clang 的 `-###` 输出确认自动把快照的 libstdc++ 头文件目录加入搜索路径。两次准备试跑修正了头文件收据的定位条件，最终通过。 [RPM 及头文件 SHA256](../../tools/bolt/results/task190/headers.json) · [A.cpp 冒烟收据](../../tools/bolt/results/task190/A-smoke.json) · [clang 搜索路径](../../tools/bolt/results/task190/A-search-paths.txt) · [本地准备日志](../../tools/bolt/results/task190/preparation-logs.json)

## 编排

候选基线为 `c2dadebafcfa02aef7f82635c889d77640580036`。阶段从 G2-D 连续执行到 G8-D。G4 仅通过 `gbs build` 使用 GBS 已有权限，使用快照 `tizen-base-dev_20261127.025007`。G4 的临时配方复用并行调度脚本，G5 在同一构建根中复用物件。G7 保持 `-stale-threshold=5` 及 R、S/N 的 5% 上限。任一阶段失败时保留首错并停止。独立产出 D 的 UNQUALIFIED 清单后只对现有候选分支提交一次普通快进推送。 [187 资源与快照依据](187_night.md)

G2-D 和 G3-D 串行执行，主机 MemAvailable 至少 8 GiB 才启动，MemoryMax 为 MemAvailable 减 4 GiB 后封顶 6 GiB。G4-D 起按原规则计算，MemAvailable 减 8 GiB 后封顶 20 GiB，按页取整。最低档为 2/2/1（10 GiB），4/4/1 需要 14 GiB，G6 需要 16 GiB。完整构建的磁盘准入为 336,578,967,135 B，运行中磁盘看门狗为 42,949,672,960 B。等待中每 10 分钟重测，进入等待、启动阶段和阶段完成分别提交并推送。 [内存边界验证](../../tools/bolt/results/task190/memory-policy.json)
<!-- stages -->
## 阶段与资源

| 阶段 | 结论 | 耗时（秒） | MemoryMax（B） | 证据 |
|---|---|---:|---:|---|
| G1-D | REUSED | 1,823（187） | — | [插桩 clang SHA256](../../tools/bolt/results/task190/G1-D.json) |
| G2-D | PASS | 206.322 | 6442450944 | [阶段收据](../../tools/bolt/results/task190/G2-D.json) |
| G3-D | PASS | 12.245 | 6442450944 | [阶段收据](../../tools/bolt/results/task190/G3-D.json) |
| G4-D | STOP | 28.668 | 11253805056 | [阶段收据](../../tools/bolt/results/task190/G4-D.json) |
| G5-D | 待执行 | — | — | — |
| G6-D | 待执行 | — | — | — |
| G7-D | 待执行 | — | — | — |
| G8-D | 待执行 | — | — | — |

[阶段状态变化及准入测量](../../tools/bolt/results/task190/transitions.jsonl)

首错原文。

```text
subprocess.CalledProcessError: Command '['/usr/bin/gbs', '-c', '/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/gbs.conf', 'build', '-A', 'x86_64', '-B', '/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/gbs-root', '-c', '36986ea8fb29d0a85fb48ff99494e4a060c30ed6', '--threads=1', '--define', 'jobs 2', '--define', '_smp_mflags -j2', '--define', '_costomized_smp_mflags -j2', '--define', 'mlgo_build_jobs 2', '--define', '_with_clang_pgo 1', '--define', '_without_clang_bolt 1', '--baselibs', '--style=tar', '--no-patch-export', '--upstream-branch', 'task190-generation-export', '--upstream-tag', 'upstream/22.1.8', '--spec', 'llvm.spec', '/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4-source']' returned non-zero exit status 1.
```
