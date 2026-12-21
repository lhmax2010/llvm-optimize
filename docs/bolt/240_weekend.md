# Chromium 训练覆盖与整包对比

Chromium 单核 L3/G 配对 CPU 比值为 1.0423 [1.0383, 1.0456]，L3/L0 为 0.9615。 Chromium 整包成功完成 0 次。完整 Chromium 实测可用 93,288,710,144 B，单次预计准入线 180,388,626,432 B，等待磁盘满足后继续。

## 配置与预算

以 67192b4e、Base-Dev 20261214.053025 及正式 QB 的 CMake 项目、代码生成和 MLGO 参数为准。私有根按指定快照校验并提取 128 个 RPM，94 个 NEVR 与 T3 构建日志不同。正式 T3 的 bootstrap 为22.1.8-1.8，本地私有根为 22.1.8-1.9，实际 Clang SHA256 为 be80264cbefde5ec14e6c765683e8a245c0ab4e5a64d241529976b251fe83857。构建只请求 Clang、strip、BOLT 等必要目标，编译和链接调度可随内存选择。原 D profdata 和 fdata，以及三套基准输入已复核摘要。G1 加入指定快照的 compiler-rt，私有资源根将它提供的 profiling 归档链接到驱动查找的目标目录。补齐后 G1/G4 的 5,357 条主编译边参数全部一致。 [G1/G4 参数检查](../../tools/bolt/results/task240/G1-G4-flags.json) · [G1 专用运行库](../../tools/bolt/results/task240/instrumentation-runtime.json)。Ninja 配置预检审计 23,342 条边，5,357 条编译使用 profile，违规数为零，62.811 秒、4 个 worker、60 次 Ninja 调用。 [根依赖](../../tools/bolt/results/task240/llvm-root-packages.json) · [工具和 CMake](../../tools/bolt/results/task240/llvm-root-tools.json) · [D profile 与留出集](../../tools/bolt/results/task240/inputs-verified.json) · [Ninja 门禁原文](../../tools/bolt/results/task240/ninja-preflight.txt)

用快照的 ARM libstdc++ 和 Linux UAPI 头，bootstrap Clang 已通过原训练 A.cpp 的 armv7l 冒烟编译。L0 的原始 clang 链接边已通过产品重放解析。两项均为轻量预检。 [ARM 冒烟](../../tools/bolt/results/task240/cross-preflight.json) · [重链接检查](../../tools/bolt/results/task240/L0-relink-preflight.json)

239 记录可用 227,076,886,528 B。12 月 18 日初测为 164,668,784,640 B，以阶段实测为准。L0 启动前源码、构建根和配置已落盘。参照 228 整包构建约 21.0 GB 的磁盘余量振幅，精简构建估计追加 50 GiB 工作空间，另保留 40 GiB 看门狗空间。Chromium 训练选源估算 34 GB，参照 237 的 30.5 GB 峰值。完整编译单次预留 128 GiB 工作空间，包括源码、导出压缩包、约 4.1 万对象、ThinLTO 和打包。预估全套至少 14 小时，参照 QB x86_64 单轮 9,298 秒（-j20）和本机的 -j6。各重阶段以 systemd 用户单元串行，MemoryMax 为 MemAvailable 减 4 GiB，无 CPUQuota，40 GiB 磁盘看门狗只停止本单元。12 月 19 日直接启动，取消周一截止和单阶段运行时限。资源不足时仍按磁盘和内存准入条件处理。 [阶段状态](../../tools/bolt/results/task240/state.json) · [启动方式](../../tools/bolt/results/task240/manual-start.txt)

## E3 检查点

L0 首次启动时，重复传入裸编译器名使 CMakeCache 保存了相对值，产品 Ninja 门禁无法为两个尚未生成的 ORC 测试编译器调用选用 bootstrap 驱动。已把同一个快照驱动显式写成 /usr/bin/clang 和 /usr/bin/clang++，重新执行同一门禁。 [首次错误原文](../../tools/bolt/results/task240/l0-first-ninja-gate.log.gz)

| 阶段 | 状态 | 秒数或日志 |
| --- | --- | --- |
| L0 精简构建及 BOLT、strip | PASS | 1209.5 |
| L0/T3 Chromium 40 TU | PASS | 1193.9 |
| L0/T3 Tizen 30 TU | PASS | 722.5 |
| L0 同等性门禁 | PASS | 4.6 |
| Chromium 15 个训练输入 | PASS | 34.1 |
| G1 插桩及 G1/G4 参数门禁 | PASS | 972.2 |
| G2 计数器门禁与 G3 合并 | PASS | 287.3 |
| G4 PGO 构建及 G5 重链接 | PASS | 1072.5 |
| G6 BOLT 训练、G7 过期与 strip 门禁 | PASS | 499.6 |
| Chromium 40 TU，单核 | PASS | 2835.9 |
| Chromium 40 TU，双核 | PASS | 1840.8 |
| Tizen 30 TU，单核 | PASS | 1899.0 |
| Tizen 177 TU，七核 | PASS | 1556.3 |
| Blink 单个 TU 的阶段跟踪 | PASS | 306.7 |
| E3 基准汇总 | PASS | 11.8 |

G4 上次在创建 experiment-manifest 时缺少 build-l3 父目录，Ninja 尚未启动。G4 现在先创建父目录，再根据已通过的 G1 和 38 个 G2/G3 输入收据生成私有清单。 G3 profdata SHA256 为 7127a12f50dbde3635baf7990dd1c0284bd83b492c3705d2a3bd1c72deec6fe5，清单 SHA256 为 b6f72850327b3be491c6c26fc2604dc8ee541682838a77f7dbba6e6c4346befb。 [产物来源与摘要](../../tools/bolt/results/task240/g4-g5-manifest-handoff.json)

静态预演核对 501 项文件或目录交接，未执行构建。 [逐阶段生产者和当前状态](../../tools/bolt/results/task240/resume-handoffs.tsv)

G4 续跑在 2026-12-20T22:21:06-08:00 核对 systemd 单元仍在运行，Ninja 实际进度为 114 / 3758。 [启动采样](../../tools/bolt/results/task240/g4-g5-live.json)

12 月 20 日续跑复用 L0，核对 15 份训练 .ii 和 40 份留出 .ii 的摘要、源路径和对象路径后，从 G1 接续。 [训练输入核对](../../tools/bolt/results/task240/chromium-training-verification.json)

Chromium 稀疏检出保留 13 项有本地变动的路径，作为清理警告记录。 [清理记录](../../tools/bolt/results/task240/chromium-training-cleanup.json)

E3 各时段每种模式先用同一 L0 在所选 P 核上重复编译 30 个校准 TU。两轮的 CPU 和墙钟相对差分别须不超过 3% 和 5%，空闲窗口的各选定核心最高忙碌比须不超过 10%。正式轮前后也复核 governor 和空闲忙碌比例，未达标的轮次保留在校准目录。未达标时等待 15 分钟再试。选定 P 核发现 glibc 探测时，不接受该轮，记录后复测。

已记录 2 次选定核心上的 glibc 探测活动。
- chromium-1core-G-L0-L3，glibc_before，P 核 [1]。 [准入原文](../../tools/bolt/results/task240/chromium-1core-G-L0-L3/calibration/rejected-round-1-1797836314686676910.json)
- tizen177-7core-L0-L3，glibc_after，P 核 [1]。 [准入原文](../../tools/bolt/results/task240/tizen177-7core-L0-L3/calibration/rejected-round-7-1797842674191629334.json)

| 语料与对比 | 配对 CPU 比值 | 95% CI |
| --- | ---: | --- |
| chromium | 1.0011 | [0.9999, 1.0024] |
| tizen30 | 1.0025 | [1.0014, 1.0035] |
| chromium-dual-L3/G | 1.0402 | [1.0362, 1.0434] |
| chromium-dual-L3/L0 | 0.9628 | [0.9609, 0.9648] |
| chromium-single-L3/G | 1.0423 | [1.0383, 1.0456] |
| chromium-single-L3/L0 | 0.9615 | [0.9595, 0.9637] |
| tizen177-L3/L0 | 1.0143 | [1.0117, 1.0172] |
| tizen30-L3/L0 | 1.0018 | [0.9995, 1.0040] |

Tizen +1% 检查失败。

| 套件 | 变体 | CPU 中位数（IQR），秒 | 墙钟中位数（IQR），秒 | 最大 RSS，MiB |
| --- | --- | ---: | ---: | ---: |
| chromium-1core-G-L0-L3 | G | 87.04 (0.05) | 87.12 (0.03) | 2935.7 |
| chromium-1core-G-L0-L3 | L0 | 94.47 (0.04) | 94.54 (0.03) | 2964.9 |
| chromium-1core-G-L0-L3 | L3 | 90.80 (0.06) | 90.87 (0.07) | 2926.3 |
| chromium-1core-T3-L0 | L0 | 98.53 (0.08) | 98.62 (0.12) | 2943.7 |
| chromium-1core-T3-L0 | T3 | 98.60 (0.16) | 98.68 (0.16) | 2964.8 |
| chromium-2core-G-L0-L3 | G | 91.60 (0.09) | 49.87 (0.05) | 2935.7 |
| chromium-2core-G-L0-L3 | L0 | 99.13 (0.08) | 53.91 (0.09) | 2964.9 |
| chromium-2core-G-L0-L3 | L3 | 95.46 (0.06) | 51.93 (0.02) | 2926.3 |
| tizen177-7core-L0-L3 | L0 | 79.98 (0.54) | 21.74 (0.11) | 707.5 |
| tizen177-7core-L0-L3 | L3 | 80.12 (1.66) | 21.73 (0.47) | 688.6 |
| tizen30-1core-L0-L3 | L0 | 59.45 (1.25) | 59.53 (1.24) | 707.5 |
| tizen30-1core-L0-L3 | L3 | 60.12 (0.67) | 60.19 (0.67) | 688.4 |
| tizen30-1core-T3-L0 | L0 | 59.44 (0.03) | 59.51 (0.03) | 692.4 |
| tizen30-1core-T3-L0 | T3 | 59.45 (0.01) | 59.54 (0.05) | 707.6 |

已完成的各轮次，开始和结束采样均为 performance。逐核频率和负载保存在原始数据中。

| Blink 阶段 | 237 G | 237 T3 | 本轮 G | L0 | L3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ExecuteCompiler | 16.545 | 18.842 | 17.281 | 19.326 | 19.035 |
| Frontend | 15.644 | 17.937 | 16.369 | 18.390 | 18.109 |
| Backend | 0.799 | 0.810 | 0.831 | 0.832 | 0.823 |
| ParseClass | 8.529 | 9.754 | 8.924 | 10.009 | 9.881 |
| InstantiateClass | 5.506 | 6.317 | 5.736 | 6.478 | 6.355 |
| InstantiateFunction | 6.961 | 8.196 | 7.189 | 8.369 | 8.281 |

单位为秒。237 的 governor 为 powersave。

## Chromium 完整编译

完整 Chromium 实测可用 93,288,710,144 B，单次预计准入线 180,388,626,432 B，等待磁盘满足后继续。

两边使用相同 Unified-Dev Profile、Base-Dev 快照、x86_64、-j6 和独立 GBS 根。QB 的累计步长、整包墙钟与 40 TU 的进程 CPU 分别报告。


## 下一步

下一项可固定输入，分别测 BOLT 原代码段布局和 Clang 版本差异。

周末测试全部结束后，请把 governor 恢复为 powersave。
