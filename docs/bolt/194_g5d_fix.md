# 194 · G5-D 运行时依赖核对与 D profile 接续

<!-- summary -->
**D 成对 profile 已完成并快进推送。** 候选 head `2cc2f3c439f087f54492d2aa6802d7d68a53149a`。 Base-Dev QB 分支 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`，快照 `tizen-base-dev_20261127.025007`。
<!-- /summary -->

## 193 的失败原因

193 已完成 G4-D，PGO Ninja 门禁 0 违规，运行时门禁检查了 225 个归档和 133 个 ELF。随后在 G5-D 完成了 BOLT 工具、clang 重链及 `llvm-strip --strip-debug`。失败发生在收集运行时依赖时。旧工具 `handoff.py` 的 `retain_runtime` 在宿主进程中直接执行 **构建根自己的** `ld-linux-x86-64.so.2 --library-path <构建根>/usr/lib64 --list <ELF>`。G5 的编译、链接和 strip 才在构建根命名空间内。旧检查对 `=>` 左侧一律要求库文件名，因此把 ELF 解释器的绝对路径误判为额外依赖。193 的原文如下。 [193 失败记录](../../tools/bolt/results/task193/G5-D-state.json) · [162 原地交接](162_g_chain.md)

~~~text
RuntimeError: unexpected runtime dependency: 	/lib64/ld-linux-x86-64.so.2 => /home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/usr/lib64/ld-linux-x86-64.so.2 (0x000073e7d3512000)
~~~

T 的对照取 160 任务建树上后续成功 G5 的 `runtime-artifacts.json`，按 162 确立的原地交接方式复核。T 已收录七个动态库和系统加载器。194 用 `bwrap --ro-bind <构建根> /` 在相同类型的非特权命名空间中直接执行 `/usr/lib64/ld-linux-x86-64.so.2 --inhibit-cache --library-path /usr/lib64 --list <ELF>`，清空环境。允许来自 `/lib64` 或 `/usr/lib64` 的同名库。绝对路径的左侧别名只适用于系统加载器，且两条路径必须解析为同一构建根加载器。每条非 VDSO 记录都按 T 收据的名称检查，解析到根外、未解析依赖、陌生格式及重复项均拒绝。本地检查修复不改产品 helper、配方或门禁。 [本地检查实现](../../tools/bolt/results/task194/runtime194.py)

T 实物正例通过。D 的 clang、llvm-bolt、merge-fdata 各自解析的依赖与 T 收据的 8 个名称完全一致。表中保留各项的 SHA256，T、D 同名库来自各自构建根，8 个 SHA256 均不同。实际带有 `DT_NEEDED: libtinfo.so.6` 的 ELF 在命名空间内能被加载器列出，但被允许清单拒绝。直接指向其他根的路径和间接通过符号链接越界的路径也都被拒绝。首轮 T 夹具把整套私有库覆盖后，命名空间里的 `/usr/bin/env` 先因缺 `libcrypt.so.1` 退出。复测改为由命名空间直接启动加载器，加载器和目标 ELF 的依赖范围均有原始输出。 [T/D 对照、正反例及命令](../../tools/bolt/results/task194/runtime-comparison.json)

## 产物核对与接续

193 的 G4-D 收据登记了 clang RPM 的 SHA256，没有单独登记构建目录中的 clang ELF 全文件 SHA256。194 复核该 RPM 和成功日志的 SHA256，并把 RPM 提取的 clang-22 与构建树内 clang-22 的 `.text` 大小和 SHA256 逐项核对。实际将用于 BOLT 的 `clang-with-relocs` 用 193 独立重链收据核对全文件 SHA256，同时核对两个 BOLT 工具及插桩归档。G5 复用这些成品，只接续依赖收集。 [G4 与重链产物收据](../../tools/bolt/results/task194/G4-D-reuse.json)

G5 至 G8 串行。按 194 修正，MemoryMax 从 MemAvailable 中扣除 4 GiB 后按页向下对齐，上限 20 GiB。G5、G7、G8 下限 8 GiB，编译、ThinLTO、链接并行度为 2/2/1。只有 systemd 确认的 cgroup OOM 才保留首轮产物与原始日志，等 MemAvailable 超过该轮开始和退出时的读数后重试一次。G6 下限 16 GiB，即主机至少 20 GiB，BOLT 插桩只用一个线程。 [实际 cgroup OOM 夹具](../../tools/bolt/results/task194/cgroup-oom-fixture.txt)工作单元 swap 为 0，CPUQuota 800%，Nice 10，CPUWeight 50，IO idle。磁盘看门狗 42,949,672,960 B。每次等候、开始、完成或停止都记录状态。候选集成只允许以已核对的回退 head 为直接父提交，D 行维持 `UNQUALIFIED`，T 行逐项不变。

<!-- dynamic -->
## 阶段状态

| 阶段 | 状态 | PST 时间 | MemAvailable（B） | MemoryMax（B） | 可用磁盘（B） | 耗时（秒） |
|---|---|---|---:|---:|---:|---:|
| G5-D | PASS | 2026-12-03T20:03:10-08:00 | 16476311552 | 12181344256 | 310551965696 | 3.766 |
| G6-D | PASS | 2026-12-04T07:34:31-08:00 | 24280797184 | 21474836480 | 134363238400 | 360.471 |
| G7-D | PASS | 2026-12-04T07:35:24-08:00 | 25553170432 | 21258203136 | 131295555584 | 41.903 |
| G8-D | PASS | 2026-12-04T07:37:20-08:00 | 25811628032 | 21474836480 | 131040210944 | 106.159 |

[G5 产物与运行时库](../../tools/bolt/results/task194/G5-D-handoff.json)

[G6 合并收据](../../tools/bolt/results/task194/G6-D-fdata.json)

[G7 过期门禁](../../tools/bolt/results/task194/G7-D-stale.json)

[D profile 与远端核对](../../tools/bolt/results/task194/D-push.json)

BOLT stale 门禁 `-stale-threshold=5`，R=0.005088%，S/N=0.000000%。
