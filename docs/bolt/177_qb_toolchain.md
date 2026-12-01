# 177 · Toolchain QB 结果诊断

**编号不匹配。** QB **1244549** 是 Tizen-Base-Toolchain 的 Guarded RELR 验证。它实际使用 `3bf2e511e562a4b434ebe0cfffc84fb694c897f5`，对应 `sandbox/liushanshan/lld-qb-relr`。只读复核时父构建与三架构合并子构建 1244550 仍为 Running，未发布逐架构终态和包日志。预期的 `f048dbf831b3ccb3b46ca3bd57c43d517aa7137b` 在 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`，实际 QB 编号为 **1244197**，其子构建 1244199 为 Failed。下文的失败和成品诊断均来自 1244197。 [1244549 总览](https://quickbuild.tizen.org/build/1244549/overview) · [1244197 总览](https://quickbuild.tizen.org/build/1244197/overview) · [Gerrit 分支核对](../../tools/bolt/results/task177/gerrit-refs.tsv) · [源码发布清单](../../tools/bolt/results/task177/standard-manifest.xml)

**1244197 三架构 LLVM 包均通过。** 项目失败来自下游包。x86_64 的五个失败包在 PS7 的 QB 1241535 已以相同诊断失败。两个 ARM 架构的加速包都包含本机直接启动即退出 139 的 x86_64 clang。原始 x86_64 成品与 PS7 加速包在同一加载环境中均可以启动。证据将 ARM 问题定位到加速包生成链的 ELF 重写。 [加速包启动原文](../../tools/bolt/results/task177/accel/local-launch.txt) · [ELF 程序头映射](../../tools/bolt/results/task177/accel/header-map.json)

## 逐架构结论与首错

下游首错按各包 worker 日志的开始时刻加日志秒数排序。表中的失败数来自发布目录。LLVM 包由成功包路径及日志终止行确认。

| 架构 | LLVM 包 | 失败的下游包数 | 第一个失败包与阶段 | 首错前后各 40 行 |
| --- | --- | ---: | --- | --- |
| x86_64 | PASS | 5 | ncurses，%build 的 Autoconf 编译器探针 | [原文](../../tools/bolt/results/task177/first-errors/x86_64-ncurses.txt) |
| aarch64 | PASS | 84 | libjpeg-turbo，%build 的 CMake 编译器探针 | [原文](../../tools/bolt/results/task177/first-errors/aarch64-libjpeg-turbo.txt) |
| armv7l | PASS | 85 | alsa-utils，%build 的 Autoconf 编译器探针 | [原文](../../tools/bolt/results/task177/first-errors/armv7l-alsa-utils.txt) |

ncurses 首错为 `checking for C compiler default output... configure: error: C compiler cannot create executables`。alsa-utils 首错的实质诊断为同一句 `configure: error: C compiler cannot create executables`。这两个 Autoconf 日志未公开底层 `config.log`。aarch64 的 CMake 编译器探针由 `/bin/aarch64-tizen-linux-gnu-clang` 触发 `Segmentation fault (core dumped)`。armv7l 的下一项 abseil-cpp 复现了目标 clang++ 的同类段错误。 [armv7l 段错误上下文](../../tools/bolt/results/task177/failure-context/armv7l-abseil-cpp.txt) · [全部失败包目录](../../tools/bolt/results/task177/failed-packages.json) · [逐包上下文](../../tools/bolt/results/task177/failure-context/) · [完整压缩日志](../../tools/bolt/results/task177/downstream-logs.tar.gz)

1244197 的三个 LLVM 日志均未出现 OpenMP 链接的 `Permission denied`。armv7l 的 `/proc/sys/fs/binfmt_misc/armeb: Permission denied` 出现在 QEMU 安装阶段，LLVM 仍成功结束。1242771 的 x86_64 确有 `libgomp.so`、`libgomp.so.1` 与 `libiomp5.so` 链接权限警告，日志继续跑到真正终止它的旧 strip 门禁。 [LLVM 三架构终止行和权限诊断](../../tools/bolt/results/task177/llvm-build-status.json) · [1242771 对照原文](../../tools/bolt/results/task177/1242771-x86_64-comparison.txt)

## x86_64 LLVM 门禁和成品

- PGO Ninja 门禁 PASS。25,940 条边，5,357 条 profile-use，879 条 runtime 编译，0 条违规。PGO 匹配结果为 `UNKNOWN method-not-qualified`，延续现行口径。
- BOLT 过期门禁 PASS，argv 有 `-stale-threshold=5`。N/M/S/U/Q = **19,654 / 164,403 / 1 / 1 / 600**。R = **0.010176%**，S/N = **0.005088%**。变基前 G7 为 **0.005088% / 0%**。两条判据均远低于 5%，本轮证据没有触发 T BOLT profile 再生成。
- 新 strip 布局门禁 PASS。与本地 V3 一样，PHDR 和可执行 LOAD 的偏移由 `0x7a00000` 移至 `0x7800000`，GNU_EH_FRAME 也前移 2 MiB。QB 的 EH_FRAME 文件位置较 V3 小 32 字节，一组原地段的位置大 64 字节。QB 多一个可分配的 `.note.gnu.build-id`，因此是 37 个可分配节，本地 V3 为 36 个。每侧均按各自 strip 前后的映射核对。
- `BOLT_DEBUG_SYMBOLS_PASS`、`BOLT_DEBUGLINK_PASS`、`BOLT_PIPELINE_PASS`、`BOLT_COMPARE_ROOT_PASS` 和 `BOLT_POST_GATE_PASS` 均出现。原生归档转换仅一次重试，原文为 `ARCHIVE_MEMBER_RETRY usr/lib64/libclangAST.a Disasm.cpp.o 8589934592 PASS`，最终通过 225 个归档。
- 运行时依赖门禁 PASS。下载成品后独立重扫 **133 个 ELF 与 225 个归档**，发布载荷可见的节、符号和动态依赖中，`__llvm_prf_*`、`__llvm_profile_*` 和 `libclang_rt.profile*` 均无命中。扫描范围是 RPM 内可见的符号表。
- x86_64 LLVM worker 日志没有终止性的内存、磁盘、超时错误。BOLT 起始和 post 的记录分别有 282,501,464,064 B、325,030,252,544 B 可用磁盘。QB 公开日志没有 worker cgroup 内存事件。

[门禁和资源原文](../../tools/bolt/results/task177/1244197-x86_64-comparison.txt) · [BOLT argv 和计数](../../tools/bolt/results/task177/x86_64-bolt-match.json) · [逐段原文与本地 V3 对照](../../tools/bolt/results/task177/strip-layout-comparison.json) · [成品扫描](../../tools/bolt/results/task177/runtime-elf-audit.json) · [RPM SHA256](../../tools/bolt/results/task177/rpm-downloads.json)

## 历史对照与最小修复

**x86_64 下游包。** 1244197 与 361624 PS7 的 1241535 都以 `-DCLANG_DEFAULT_LINKER=lld` 构建 LLVM。两个 QB 中，elfutils、keyutils、libtirpc 都命中同一 version-script 未定义符号，zlib 都因 `R_X86_64_PC32` 请求 `-fPIC`，ncurses 都中止于同一 configure 探针。1242771 的这五个下游包在公开目录中均成功，而它的 LLVM 停在旧 strip 门禁。PS7 的 LLVM 则经过旧 strip、debuglink 和 post。建议在受影响包上分别修正过时的符号导出表、共享库 PIC 对象和 ncurses 的实际探针失败。可用同一套现有 Toolchain RPM 复跑这五个包的原始命令，并检查产物及 ABI。 [PS7 LLVM 门禁对照](../../tools/bolt/results/task177/1241535-x86_64-comparison.txt) · [下游首错对照](../../tools/bolt/results/task177/downstream-historical.json)

**ARM 下游包。** 失败 buildroot 均预装 `clang-accel-x86_64-<arch>-0.4-2.2`。两个对应发布 RPM 都把 LLVM 成品变换为 `/emul/usr/bin/clang-22`，解释器指向 `/emul/usr/lib64/ld-linux-x86-64.so.2`。其程序头表均被移到文件 `0x40`，覆盖它的首个 LOAD 的文件偏移与虚拟地址都是 0，而 `PT_PHDR.p_vaddr` 错指向 `0x200040`。两份加速产物用内核解释器启动均退出 139，直接指定同一个 Tizen glibc 加载器启动则均报 `init_tls` 断言并退出 127。同一隔离环境内，原始 1244197 x86_64 clang 及 PS7 加速 clang 均返回 0。PS7 1241535、1242771 上对应 ARM 代表包曾完成构建。此次证据锁定了加速包转换后的 ELF 缺陷，尚未验证单独改回 PHDR 地址是否足以消除全部加载问题。 [加速包原文和运行回执](../../tools/bolt/results/task177/accel/) · [对照包完整日志](../../tools/bolt/results/task177/downstream-logs.tar.gz)

建议在 clang-accel 生成器中修正改写解释器时的程序头表映射。先用保留的 1244197 x86_64 clang 重打两个 accel RPM，按包含程序头表的 LOAD 重算 `p_vaddr` 并验证其余动态段和 TLS 布局。验收时直接执行两个 ARM buildroot 实际选中的 clang 入口，再对 libjpeg-turbo 和 alsa-utils 复跑编译器探针。这个验证可复用已发布的 LLVM RPM 和 profile。现有证据无需重建 LLVM 或重新训练 T。当前任务仅诊断，使用保留产物和已发布日志。

## V3q

实际 QB clang 与本地 V3 的 SHA256 不同，单核配对补测仍在运行。
