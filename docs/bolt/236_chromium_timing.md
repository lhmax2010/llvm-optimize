# chromium-efl 三组 QB 计时分析

**A0 1260641 的 aarch64 和 armv7l 构建各失败一个包，均为 `coreprofiler`，归入 c 类旧 Base 工具链兼容问题。** 失败发生在 CMake 的链接探测，`/usr/bin/ld` 在 aarch64 上找不到 `LLVMgold.so`，在 armv7l 上拒绝 ELFCLASS32 插件。三组九个 `chromium-efl` 包均构建成功，并输出了完整计时段，可以保留 A0 全部 Chromium 数据。A1 相对自带工具链 B 的整包时间增加 9.26%–12.21%，主要差异出现在 C/C++ 编译区间。最大的共享库在 aarch64 上多用 30.908 秒，在 x86_64 和 armv7l 上接近 B。相对 A0，A1 的该链接在三个架构上均更短。 [A0 QB](https://quickbuild.tizen.org/build/1260641) · [A1 QB](https://quickbuild.tizen.org/build/1260642) · [B QB](https://quickbuild.tizen.org/build/1260643)

## 一、失败排查

| QB | x86_64 | aarch64 | armv7l |
| --- | --- | --- | --- |
| A0 1260641，Base-Dev `20261210.081126` | 991 成功 | 1022 成功，1 失败（`coreprofiler`） | 1005 成功，1 失败（`coreprofiler`） |
| A1 1260642，Base-Dev `20261214.053025` | 991 成功 | 1023 成功 | 1006 成功 |
| B 1260643，Base-Dev `20261214.053025` | 991 成功 | 1023 成功 | 1006 成功 |

三个 QB 均为 Tizen-Unified-Dev、Full，Profile 为 `tizen-unified-dev_20261127.020800`。GBS 表中没有 blocked 或 unresolvable 项。三个发布 manifest 均列出 1028 个项目，唯一 revision 差异是 Chromium 的配方开关提交。 [九份 GBS 状态](../../tools/bolt/results/task236/qb-status.tsv) · [实际 QB 字段、子构建和 manifest](../../tools/bolt/results/task236/qb-inputs.json)

两个失败包均为 `coreprofiler-1.2.1-1`，三个 QB 的该项目 revision 同为 `91288c36809fcdeeeb6cc45d68e91da79f5e31d5`。CMake 已建立测试对象，在链接 ABI 探测或最小 C 程序时失败。以下是最小链接探测中的底层首错原文，证据保留首错前 40 行、首错之后到日志末尾及日志 SHA256。

**aarch64，子构建 1260648，日志第 285 行**

```text
[  292s]     /usr/bin/ld: /usr/bin/../lib64/LLVMgold.so: error loading plugin: /usr/bin/../lib64/LLVMgold.so: cannot open shared object file: No such file or directory
```

**armv7l，子构建 1260647，日志第 254 行**

```text
[   21s]     /usr/bin/ld: /usr/bin/../lib/LLVMgold.so: error loading plugin: /usr/bin/../lib/LLVMgold.so: wrong ELF class: ELFCLASS32
```

| 类别 | 核对结果 |
| --- | --- |
| a 计时补丁 | 九份 Chromium 日志均有完整 BEGIN/END、`RUN build_exit=0` 和成功的 RPM 构建结果。报错来自 `coreprofiler.spec` 的 CMake 探测。 |
| b 自带工具链 | 1260643 三架构均完成 Chromium 的 C/C++ 和链接，命令中的 Clang 路径与树内工具链一致。 |
| c A0 的旧 Base | 两个失败日志均明确指向 `/usr/bin/ld` 加载 LLVMgold。对应 A1/B 使用同一 `coreprofiler` 提交、同一 CMake 配置，ABI 检测通过。A0 安装的目标 clang、binutils release 与 A1/B 不同。日志体现的是链接插件路径或 ABI 兼容性问题，aarch64 的报错本身无法判定文件缺失源于快照清理还是打包。 |
| d worker、网络或资源 | 两个进程均进入 CMake 探测，GNU ld 返回普通错误码 1，末尾是 RPM 的构建失败。失败片段没有 OOM、超时或网络读错。 |
| e clang/lld 崩溃 | C 对象产出后由 `/usr/bin/ld` 报 LLVMgold 加载错误，Clang 驱动转报退出码 1。日志没有编译器 ICE 或信号退出。 |

九份 Chromium 构建日志的依赖安装均未出现 `coreprofiler`，A0 Chromium 的三个 RPM 全部成功。失败包从 GCC 对照池排除。计时补丁无需修复，复测可用同一组候选。 [aarch64 首错上下文](../../tools/bolt/results/task236/A0-aarch64-coreprofiler-first-error.txt) · [armv7l 首错上下文](../../tools/bolt/results/task236/A0-armv7l-coreprofiler-first-error.txt) · [同源成功实验与安装行](../../tools/bolt/results/task236/coreprofiler-diagnosis.json)

## 二、计时数据和配对结果

### 构建输入与 worker

A0/A1 实际 revision 为 `1724232c54a704e69fbc7e321d81f5cd5deaac23`，B 为其子提交 `d51652eb47a2e10766135ae5bc6e4e3df2304a34`。同架构三组均 `-j20`，完整目标顺序相同，armv7l 都另含 `node-runtime`。各类计时边数也完全相同。 [候选提交与展开](235_chromium_sandbox.md) · [九份原始计时段及日志锚点](../../tools/bolt/results/task236/)

| 架构 | Ninja 总步数 | `.o` 步数 | Chromium worker A0 / A1 / B，均为 `ip-192-168-56-*` |
| --- | ---: | ---: | --- |
| x86_64 | 52,103 | 40,977 | 230 / 25 / 92 |
| aarch64 | 51,874 | 40,748 | 43 / 122 / 216 |
| armv7l | 51,020 | 39,895 | 143 / 129 / 171 |

- **A0 和 A1。** x86_64 编译 argv 指向 `/usr/bin/clang++`，链接命令显式 `-fuse-ld=lld -B…/usr/bin`，对应 `/usr/bin/ld.lld`。两组 x86_64 的 clang/llvm 同为 22.1.8，RPM release 分别为 1.8 和 1.9。ARM 的编译及链接搜索目录均为 `/emul/usr/bin`，实际用 x86_64 交叉工具链。两个架构的 `clang-accel` 分别为 0.4-1.1 和 0.4-1.2，来自相应 Base 的 x86_64 LLVM。armv7l 的目标 clang RPM release 在 A0/A1 为 1.9/1.7，目标 RPM 号与执行的 `/emul` 驱动分开记录。 [worker 命令与依赖](../../tools/bolt/results/task236/chromium-timing.json) · [任务 235 的 lld 文件摘要](../../tools/bolt/results/task235/lld-rpm-headers.tsv)
- **B。** x86_64 从 `third_party/llvm-build/Release+Asserts/bin/clang++` 执行，ARM 从 `tizen_src/buildtools/llvm-22/bin/clang++` 执行。链接样例保留 `-fuse-ld=lld`，无 GBS 的 `-B` 覆盖，按驱动同目录选 `ld.lld`。固定提交内四个 Clang/lld 载荷含 `22.0.0git` 字符串，Chromium 的 `cr_build_revision` 是 `llvmorg-22-init-14273-gea10026b-2`。版本核对依据日志、RPM 元数据和树内二进制，worker 日志没有最终 lld 的独立 `--version` 输出。 [实际 argv](../../tools/bolt/results/task236/chromium-timing.json) · [B 的 Git blob 与版本](../../tools/bolt/results/task236/bundled-toolchain.txt)

### A1 对 B

| 架构 | `.o` 累计时间差 | `.o` 覆盖区间差 | 全部链接累计时间差 | 整包墙钟差 |
| --- | ---: | ---: | ---: | ---: |
| x86_64 | +17,826.633 s (+12.54%) | +890.470 s (+12.14%) | +8.640 s (+3.22%) | +859 s (+10.18%) |
| aarch64 | +20,317.897 s (+14.12%) | +1,024.203 s (+13.72%) | +35.301 s (+13.68%) | +1,118 s (+12.21%) |
| armv7l | +17,567.178 s (+12.58%) | +875.443 s (+12.09%) | −11.922 s (−4.16%) | +816 s (+9.26%) |

每格为 A1 减 B，百分比以 B 为分母。`.o` 累计时间是各并行步骤的 elapsed 总和，覆盖区间是首个编译开始到末个对象完成。链接累计为 LINK_SO 和 LINK_EXE 的时间和，同时发生的边会叠加。覆盖区间跨越编译阶段，不能当作链接独占墙钟。 [两组原值、比值与差值](../../tools/bolt/results/task236/chromium-stage-pairs.tsv)

| 架构 | `libchromium-impl.so` A1 / B | `chrome_tizen` A1 / B | `libchromium-ewk.so` A1 / B |
| --- | --- | --- | --- |
| x86_64 | 192.292 / 191.752 s，+0.540 s (+0.28%) | 0.118 / 0.104 s，+0.014 s (+13.46%) | 0.716 / 0.666 s，+0.050 s (+7.51%) |
| aarch64 | 220.184 / 189.276 s，+30.908 s (+16.33%) | 0.205 / 0.138 s，+0.067 s (+48.55%) | 0.729 / 0.702 s，+0.027 s (+3.85%) |
| armv7l | 173.444 / 175.897 s，−2.453 s (−1.39%) | 0.124 / 0.106 s，+0.018 s (+16.98%) | 0.691 / 0.707 s，−0.016 s (−2.26%) |

| 架构 | A1 / B 的 LINK_SO 覆盖 | A1 / B 的 LINK_EXE 覆盖 | A1 / B 的最后对象之后的墙钟 |
| --- | --- | --- | --- |
| x86_64 | 7835.758 / 6982.408 s | 8156.773 / 7274.226 s | 192.293 / 191.753 s |
| aarch64 | 8146.949 / 7149.475 s | 8429.166 / 7410.769 s | 220.186 / 189.279 s |
| armv7l | 7769.114 / 6942.825 s | 8059.437 / 7187.330 s | 173.446 / 175.899 s |

九个 `TAIL_LINK` 清单都只有 `libchromium-impl.so`，它在最后一个 `.o` 完成后 0–6 ms 内启动。整包时差的量级与编译区间相符。aarch64 的主共享库额外耗时约 31 秒，相对整包多出的 1118 秒只占约 2.8%。小于一秒的两个链接应按绝对时差解读。 [逐输出路径的链接起止、时长与比值](../../tools/bolt/results/task236/chromium-link-pairs.tsv) · [进入最慢链接列表的未配对路径](../../tools/bolt/results/task236/links-missing-from-pair.json)

### A1 对 A0

| 架构 | `.o` 累计 / 覆盖差 | 全部链接累计差 | `libchromium-impl.so` A1 / A0 | 整包墙钟差 |
| --- | --- | ---: | --- | ---: |
| x86_64 | −413.194 s (−0.26%) / −34.083 s (−0.41%) | −33.749 s (−10.87%) | 192.292 / 196.165 s，−3.873 s (−1.97%) | +20 s (+0.22%) |
| aarch64 | +4,477.964 s (+2.80%) / +231.748 s (+2.81%) | −23.092 s (−7.30%) | 220.184 / 238.685 s，−18.501 s (−7.75%) | +231 s (+2.30%) |
| armv7l | +2,814.319 s (+1.82%) / +139.175 s (+1.74%) | −17.513 s (−5.99%) | 173.444 / 178.249 s，−4.805 s (−2.70%) | +109 s (+1.15%) |

`libchromium-ewk.so` 也均更短，分别少 0.082、0.056、0.090 秒。`chrome_tizen` 分别变化 −0.006、+0.017、−0.036 秒。三架构的最大链接和全部链接累计耗时都下降。本轮未观察到 A1 发布组合相对 A0 的主链接变慢。两套 Base 的 lld 文件摘要不同，不能将差值归因于 PGO 本身。 [完整的逐路径配对表](../../tools/bolt/results/task236/chromium-link-pairs.tsv) · [A0 和 A1 的 lld RPM 摘要](../../tools/bolt/results/task235/lld-rpm-headers.tsv)

### GCC 对照与补跑判断

每架构从 233 已知使用 GCC 的包中，按历史时长 10–30、30–90、90–240、至少 240 秒四档固定种子各抽 16 个。候选必须三组均成功、唯一源项目 commit 相同，且 profiling 的版本与 GBS 相符。逐份日志接受明确的 GCC 编译命令，或 GCC 配置加真正的对象编译。排除混合、无法辨认、出现 lld 选择或 Chromium 安装的日志。时长取 worker 日志的包开始和包结束。x86_64 的 `python3-pycurl` 日志在公开库与 GBS 详情均返回 404，剔除一个三组配对。以下为逐包时长比的几何均值和按包重抽 10,000 次的 95% bootstrap 区间。 [191 个对照配对](../../tools/bolt/results/task236/gcc-control-pairs.tsv) · [逐日志 GCC 与 worker 证据](../../tools/bolt/results/task236/control-log-audit.json)

| 架构 | 对照包数 | GCC A1/B | GCC A1/A0 | 每侧与同次 Chromium 同主机的配对数 |
| --- | ---: | --- | --- | ---: |
| x86_64 | 63 | 1.009 [0.956, 1.065] | 0.963 [0.893, 1.034] | 63/63 |
| aarch64 | 64 | 0.957 [0.891, 1.028] | 1.010 [0.943, 1.083] | 64/64 |
| armv7l | 64 | 1.038 [0.982, 1.100] | 1.059 [1.007, 1.116] | 64/64 |

每组每架构内，入选包和 Chromium 均在上一张 worker 表所列的同一主机。任意两组使用不同主机。区间反映这些 worker 与环境上不同对照包的波动，Chromium 的每个组合只有一次运行，且短包无法模拟长 ThinLTO 链接的资源行为。只看历史耗时至少 30 秒的对照时，armv7l 的 A1/B 区间为 [1.017, 1.122]，更接近 Chromium 的 +12.09% 编译区间。 [bootstrap 与长包敏感性](../../tools/bolt/results/task236/gcc-control-statistics.json)

- **x86_64 A1/B。** 编译区间 +12.14% 与整包 +10.18% 超过 GCC 对照的 +6.48% 上界。链接累计 +3.22% 和最大链接 +0.28% 均在对照区间内。
- **aarch64 A1/B。** 编译区间 +13.72%、整包 +12.21%、链接累计 +13.68% 和最大链接 +16.33% 均超过 GCC 对照的 +2.79% 上界。本轮在该架构观察到明确的链接时差，需复测其稳定性。
- **armv7l A1/B。** 整包 +9.26% 和最大链接 −1.39% 位于 GCC 对照区间内。编译区间 +12.09% 落在长包对照区间内，接近 +12.16% 的上界。链接累计 −4.16% 短于对照下界，记录为这一次运行的变化。
- **A1/A0。** 三架构的编译区间和整包时差量级小。armv7l 的 GCC 对照整体显示 A1 worker 更慢，Chromium 最大链接反而短 2.70%。aarch64 的最大链接下降 7.75%，也超出该架构对照下界。各架构都没有主链接变慢的观察证据。
- **需要补跑 4–6，顺序 B → A1 → A0。** armv7l 的整包差与机器估计接近，x86_64 和 armv7l 的主链接几乎持平，A1/A0 的关键差值也小。保留原快照、提交和 `-j20`，尽可能在同一主机池交错分配各组，并记录实际主机。补齐同组两个 Chromium 原值后，再用同组极差核验组间差。 [235 的三组参数](235_chromium_sandbox.md)

## 三、aarch64 主链接复验方案

本轮 aarch64 的 `libchromium-impl.so` 链接增加 30.908 秒。候选解释包括 lld 版本或打包差异、两套 Clang 产生的 ThinLTO 输入、并发与内存压力，以及训练覆盖。现有批次记录描述的是 Clang 的 BOLT 重写。若 lld 缺少专门的训练或 BOLT，改变其热点覆盖可能影响链接，但需先验证发布 lld 的 ELF、构建参数与 profile 证据。公开日志里可见的子链接使用 `-flto=thin` 和 `thinlto-jobs=all`，这些命令不足以确认最终共享库实际的线程数。 [批次 2 构建记录](212_upload.md) · [本轮可见链接命令](../../tools/bolt/results/task236/chromium-timing.json)

1. 在获准的后续构建中，分别从 aarch64 A1 和 B 的同源成功构建提取 `libchromium-impl.so` 的完整 argv、展开的响应文件、sysroot 和对应的 lld SHA256。只在捕获运行向 Clang 传 `-Wl,--reproduce=<组别>.tar`，用 tar 中的 `response.txt` 固定输入和选项。记录原输入哈希和占用，捕获时长与测量分开。 [lld reproduce 选项](https://github.com/llvm/llvm-project/blob/llvmorg-22.1.8/lld/ELF/Options.td#L390-L392)
2. 在共享 PC 的隔离工作区确认磁盘、峰值内存预算与 x86_64 loader 兼容性。单任务执行，固定 CPU 亲和性、`--threads=N`、`--thinlto-jobs=N`，固定缓存状态与独立输出路径。每组交错重复至少三次，记录 wall、user+sys、峰值 RSS；单独运行 `--time-trace` 观察 ThinLTO 后端、符号解析和写出。 [lld 线程和 trace 选项](https://github.com/llvm/llvm-project/blob/llvmorg-22.1.8/lld/ELF/Options.td#L444-L454) · [ThinLTO 并发选项](https://github.com/llvm/llvm-project/blob/llvmorg-22.1.8/lld/ELF/Options.td#L646-L654)
3. 做输入 × 链接器交叉。固定 A1 的对象与参数重放 A0、A1、B 的 lld，估计 linker 二进制差异。再固定同一个能读两边 bitcode 的 lld，对照 A1 和 B 的输入包，估计输入贡献。记录不兼容组合及首错。若差异随链接器走，优先审计发行版、PGO 覆盖和 BOLT 可行性；若随输入或线程配置走，则优先定位 IR/LTO 工作量、缓存与内存。记录输出摘要、ELF 架构、DT_NEEDED 和导出符号。此方案仅设计，尚未执行。
