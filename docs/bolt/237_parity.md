# Tizen Clang 的 Chromium 编译速度定位

已完成 A1 x86_64 配置下的 40 个 Chromium TU 固定语料，四变体配对测量已启动。G 和 T3 均采用 ThinLTO、PGO 和 BOLT。已定位训练输入、链接和运行库的差异，它们的速度影响仍待验证。任务 236 的 12–14% 是 QB 观察值，固定输入配对结果、优化收益和持平方案尚待测量。

## 准备阶段预算

复用任务 235 对 `93b0402c` 的深度 1 对象包，在本任务目录展开固定源码。Git 树有 846,663 个文件，逻辑大小 21.29 GB，按每文件 4 KiB 向上取整为 23.55 GB。按 236 的 A1 x86_64 worker 安装清单，在公开仓库找到 630/630 个同 NEVR RPM，签入 repodata 的 RPM 合计 0.40 GB，安装量估算 1.68 GB。另预留 6 GB 给 GN 图、选定 TU 的生成工具及生成文件，2 GB 给 40 份预处理输入和日志，初始估算约 34 GB。预计 checkout 和 RPM 准备 15–45 分钟，GN 与依赖生成、预处理 1–3 小时，最长允许 6 小时。每次生成工作最多 `-j4`，内存 6 GiB。本任务目录的硬上限为 60 GB，另沿用 /home 的 40 GiB 共享余量看门狗。只展开到本任务目录。

GN 生成了 27,609 个目标，与 A1 一致。实际日志打印的 102 个 GN 参数及 system libs 的次序逐项一致。630 个 RPM 均按所选 repodata 的 SHA256 校验。QB 安装记录只提供 NEVR。40 个 C++ 对象均在 A1 的实际 Ninja 编译记录中出现。旧 A1 日志只有步骤完成时间，抽样按组件和源文件大小分层，G 预热后用实际耗时核对分层范围。排除了 G 生成脚本明确用作 PGO 训练输入的 Blink layout_object.cc。 [GN 对比](../../tools/bolt/results/task237/gn-parity.json) · [RPM 清单](../../tools/bolt/results/task237/a1-rpm-receipt.json) · [选源和原始命令](../../tools/bolt/results/task237/chromium-selection.json)

40 个 TU 全部用 G 按 A1 的参数预处理，合计 336,427,537 B。Blink 8 个，V8 和 base 各 7 个，Skia、net 和 components 各 6 个。准备从 06:40 到 07:14 PST，用时约 34 分钟。记录尺寸上界峰值约 30.47 GB，主进程 cgroup 峰值 6 GiB。Ninja 仅收到这些 TU 所缺的生成目标。构建日志含 1,321 个生成动作、914 个生成工具相关的 C/C++ 编译和 8 次链接。完成后已删除临时 GN out 和全部对象，保留 2,881 个用到的生成文件、40 份 .ii、原始 argv 和 SHA256。清理后 /home 可用 48,082,608,128 B。 [输入与参数](../../tools/bolt/results/task237/chromium-inputs.json) · [生成文件摘要](../../tools/bolt/results/task237/generated-headers.json) · [完整依赖构建日志](../../tools/bolt/results/task237/generated-ninja.log.gz) · [资源采样](../../tools/bolt/results/task237/prep-resources.tsv)

## 发布二进制与构建参数

| 项目 | G | T3 |
| --- | --- | --- |
| 版本 | Clang 22.0.0git，LLVM revision `efe9a8c9`，同 revision 的 LLD 22.0.0 | Clang 22.1.8，Base-Dev `20261214.053025` 的 `1.9` |
| clang SHA256 | `b8af43dd56616b3eddc5c218833cabf4281c3ebfca63c8cb3a31ad694436dca5` | `be80264cbefde5ec14e6c765683e8a245c0ab4e5a64d241529976b251fe83857` |
| 文件大小 | 106,121,632 B | 221,382,048 B |
| LLVM/Clang 链接 | 无 libLLVM.so、libclang-cpp.so 或动态 C++ 标准库依赖 | 无 libLLVM.so 或 libclang-cpp.so 依赖，动态依赖 `libstdc++.so.6` |
| PIE 与 RELRO | PIE，GNU_RELRO 和 BIND_NOW | PIE，有 GNU_RELRO，无 BIND_NOW |
| PLT 证据 | 265 条 JUMP_SLOT，37 条 GLOB_DAT | 331 条 JUMP_SLOT，55 条 GLOB_DAT |
| 加固与断言 | 导入 `__stack_chk_fail`，未见 FORTIFY 的 `*_chk` 导入。Google 打包脚本明确禁用 LLVM 断言 | 可见 10 个 FORTIFY 的 `*_chk` 导入，未见 `__stack_chk_fail` 导入。QB 正式 CMake 为 `LLVM_ENABLE_ASSERTIONS=No` |
| CET | 未见 ELF property 声明 IBT/SHSTK。反汇编在 .text.cold 中确认 490 条 endbr64 指令，.text 中为零 | 未见 ELF property 声明 IBT/SHSTK。.text 和 .text.cold 均无确认的 endbr64 指令 |
| ThinLTO、PGO、BOLT | Linux 打包脚本启用三者，需按版本与最终载荷取证 | QB CMake、Ninja PGO 门禁与 BOLT 节均有证据 |
| 分配器 | 两个候选均导入 glibc 的 `malloc/calloc/realloc/free`，依赖列表均未见单独分配器 | 同左 |

G 的 lld SHA256 为 `79eae016afd1e3771b7618c9c38b347652f7c6ec6e3d46e3114b390aa3ec8754`。ELF 重定位计数反映解析入口数量，不能据此给出 PLT 动态跳转次数。CET 以 ELF notes 和反汇编为准。 [CET 反汇编摘录](../../tools/bolt/results/task237/cet-decoded.json)两者都静态纳入 LLVM/Clang 代码，T3 保留动态 C++ 标准库。Google 的公开打包流程已采用 PGO、ThinLTO、BOLT，这些机制本身无法解释谁在 Chromium 上更快。 [ELF、loader 与 QB CMake 原文](../../tools/bolt/results/task237/compiler-forensics.json) · [Google 打包选项](../../tools/bolt/results/task237/G-packaging-options.txt)

T3 的实际 QB 初次 CMake C/C++ flags 都含 `-march=nehalem -msse4.2 -mfpmath=sse -m64 -O3 -flto=thin`、`-Wp,-D_FORTIFY_SOURCE=2`、`-ffunction-sections -fdata-sections -fexceptions -fasynchronous-unwind-tables -fomit-frame-pointer`。CMake EXE/SHARED linker flags 都含 `-fuse-ld=lld -flto=thin -ffunction-sections -fdata-sections -Wl,--gc-sections -Wl,--build-id=sha1`。这两项不包含 `-fno-plt` 或 `-fno-semantic-interposition`。正式 worker 日志中的 CMake argv 提供构建级旗标。Base-Dev 同源 G4 的实际 C++ Ninja 命令有 -fPIC。 [同源 Base-Dev 的 SemaDecl.cpp argv](../../tools/bolt/results/task237/D-same-source-G4-semadecl-argv.json) [T3 的完整 CMake argv](../../tools/bolt/results/task237/compiler-forensics.json)

Google 的训练脚本使用 Blink 的大型输入生成 PGO，并用 Clang 自己的 Sema 编译训练 BOLT。G 的原代码段约 2.00 MB，T3 约 80.73 MB。两套流程均使用 -use-old-text。原代码段大小说明布局不同。 [Google 的训练和 BOLT 源码摘录](../../tools/bolt/results/task237/G-training-and-BOLT.txt)

## 重建准入

沿用 228 的完整 Clang 打包 120 GiB 准入线（80 GiB 工作预算和 40 GiB 看门狗）。初始 /home 可用 72,993,079,296 B，空间不足以启动 E1 或 E3。E2 要求在 PGO+BOLT 上加 ThinLTO，发布 T3 已启用，原方案会复测同一配置。E4 使用用户空间解包的 mimalloc，保留原 T3 二进制与依赖，单独控制 `LD_PRELOAD`。 [228 的准入与实测构建成本](228_night.md) · [perf 权限原文](../../tools/bolt/results/task237/perf-probe.txt)

## 测量口径

单线程固定 P 核 1，正式 5 轮。多线程在独立 P 核上各运行一个 worker，正式 10 轮。采用相同主机、同一套工作目录和动态加载器，每轮轮换编译器顺序，每个变体预热一次。用 wait4 记录每个 TU 的 user+sys CPU 时间与峰值 RSS，另记录轮次墙钟。配对 CPU 比值先按同轮同 TU 计算，对每个 TU 取中位数，对全组做几何平均。95% 区间使用 10,000 次按 TU 的 bootstrap。Chromium 用 40 个固定 .ii，Tizen 用 168 的多核 177 个和单核 30 个。不同 LLVM 版本只核对编译成功。

在本机读取到 P 核 0–7 和 E 核 8–19。P 核 1–7 当前为 powersave，测试保持这一设置并逐轮记录频率和负载。比值服务于本机相同输入的比较。QB 同时受到预处理、整个 Ninja 图和 worker 差异的影响。
