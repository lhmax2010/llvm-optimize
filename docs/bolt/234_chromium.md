# chromium-efl 构建时间核查

**1258160 将 Chromium 源码内附的 Clang 与 lld 换成了 Tizen 打包的 Clang 与 lld。** 1243724 的 x86_64 使用树内 LLVM，两个 ARM 架构也使用树内的 **x86_64** 交叉 Clang，借助 `/emul` 的加载器运行。1258160 的 x86_64 使用 `/usr/bin/clang++`，ARM 使用 `/emul/usr/bin/clang++`，两者的可执行代码与只读数据和 Base-Dev 的 PGO+BOLT clang 一致。源码同时改变了 WebView 目标、ARM Rust 配置和平台实现，三架构还更换了 worker。233 观察到的 **+12.2% / +9.0% / +7.8%** 是这两次完整构建的墙钟差，无法据此判定 Tizen Clang 或 PGO 使 Chromium 变慢。建议先跑**方案 A**，固定 `93b0402c`、同一 Unified Profile，把 Base-Dev 的仅 BOLT 与 PGO+BOLT 各跑两次。方案 B 用于衡量迁移到 Tizen LLVM 的整体效果。 [旧 QB](https://quickbuild.tizen.org/build/1243724) · [新 QB](https://quickbuild.tizen.org/build/1258160) · [源码树差异](../../tools/bolt/results/task234/endpoint-files.tsv) · [六份 worker 日志摘录](../../tools/bolt/results/task234/compiler-log-excerpts.json)

## 一、源码与构建配置

旧端点为 `ddd1009452ea79f932dc850582fdaa3e9980effb`，新端点为 `93b0402cf7960845e1696727c4f23e8eee712a6f`。两边从 `4369629687a8e4444007f8529579c1095aff6e76` 分叉，旧侧独有 143 个提交，新侧独有 3 个提交。两个端点间的 cgit diffstat 共 **1,306 个文件，67,735 行新增、2,095,876 行删除**，行数是 Git 的文本统计，不能用来估算编译工作量。提交清单按侧列出作者、日期和完整 ID，文件表覆盖整个端点 diff。 [完整提交清单](../../tools/bolt/results/task234/source-commits.tsv) · [两侧逐提交父链核验](../../tools/bolt/results/task234/commit-ancestry.json) · [完整文件清单](../../tools/bolt/results/task234/endpoint-files.tsv) · [公开端点对比](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/diff/?id=93b0402cf7960845e1696727c4f23e8eee712a6f&id2=ddd1009452ea79f932dc850582fdaa3e9980effb)

| 新侧提交（从基线起） | 对构建的影响 |
| --- | --- |
| `f22e241440ea3aa162d1a4e21b2568d8ce9d5ba7` | 引入可选的 GBS LLVM 路径、目标资源目录和链接器目录，也增加可选的 spec flags 转发。 |
| `c6cd0a7967f0978d18230a6bee3825f3764bae09` | 设置 `_use_gbs_clang=1`。ARM 的 BuildRequires 同时安装加速编译器和目标架构 `clang`，目标 RPM 提供资源目录。 |
| `93b0402cf7960845e1696727c4f23e8eee712a6f` | 在正式 Ninja 之前打印 `ninja -t commands obj/base/base/time.o` 的命令。这条查询自身不编译对象。 |

[引入 GBS LLVM](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/commit/?id=f22e241440ea3aa162d1a4e21b2568d8ce9d5ba7) · [启用及补充 BuildRequires](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/commit/?id=c6cd0a7967f0978d18230a6bee3825f3764bae09) · [打印实际命令](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/commit/?id=93b0402cf7960845e1696727c4f23e8eee712a6f) · [spec 和 GN 文件逐行差异](../../tools/bolt/results/task234/toolchain-and-recipe-diff.txt)

- **CC/CXX/AR/NM/LD。** `tizen_src/build/toolchain/tizen/BUILD.gn` 第 24–34 行，两边的 Clang 分支都以 `tizen_clang_base_path/bin` 下的 `clang`、`clang++`、`llvm-ar` 作为 CC/CXX/AR，LD 为 CXX 驱动，NM 为 PATH 中的 `nm`。其 GCC 分支存在，六份日志均走 `is_clang=true`。旧 spec 第 525–529 行的 `BuildRequires: llvm` 位于 GCOV 分支，六个安装清单中旧组无 clang、clang-accel 或 llvm。新 spec 第 209–222 行明确为 x86_64 装 `clang, llvm`，ARM 装对应的 `clang-accel` 和目标架构 `clang`。 [旧工具链定义](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/plain/tizen_src/build/toolchain/tizen/BUILD.gn?id=ddd1009452ea79f932dc850582fdaa3e9980effb) · [新 spec](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/plain/packaging/chromium-efl.spec?id=93b0402cf7960845e1696727c4f23e8eee712a6f)
- **LLVM 和资源路径。** 旧 `tizen_features.gni` 按架构选 `//third_party/llvm-build/Release+Asserts` 或 `//tizen_src/buildtools/llvm-22`。新组改用 `/usr` 或 `/emul/usr`，spec 第 855–871、905–907 行检查并传入 `lld_path`，Clang 以 `-fuse-ld=lld` 和 `-B` 选同目录的 lld。两组的目标三元组相同，依次为 `x86_64-tizen-linux-gnu`、`aarch64-tizen-linux-gnu`、`armv7l-tizen-linux-gnueabi`。新 GN 传入 `-resource-dir=/usr/lib64/clang/22`（x86_64/aarch64）或 `/usr/lib/clang/22`（armv7l），旧路径取自树内 `third_party/llvm-build`。新增的 `_use_spec_flags` 转发是条件功能，日志中的实际运行没有启用它。 [旧 GN 路径](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/plain/tizen_src/build/config/tizen_features.gni?id=ddd1009452ea79f932dc850582fdaa3e9980effb) · [新 GN 路径](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/plain/tizen_src/build/config/tizen_features.gni?id=93b0402cf7960845e1696727c4f23e8eee712a6f) · [新资源目录规则](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/plain/tizen_src/build/config/tizen/BUILD.gn?id=93b0402cf7960845e1696727c4f23e8eee712a6f)
- **两边共同的 GN 选项。** `is_clang=true`、`use_lld=true`、`use_thin_lto=true`、`is_official_build=true`、`lto_level="z"`、`symbol_level=1`、`enable_mlgo=false`。`host_toolchain` 保持各架构的 `tizen_clang_x64`、`tizen_clang_arm64`、`tizen_clang_arm`，没有显式设置 `custom_toolchain`，Tizen 默认目标选择见 `BUILDCONFIG.gn` 第 285–290 行。EFL 下 `clang_use_chrome_plugins` 为 false，来自 `clang.gni` 的 `is_clang && !use_efl` 条件。大小优化路径对应 `-Oz`，ThinLTO 规则保留。新 GN 为可使用打包工具链的 MLGO 路径调整模型选择逻辑，本次两组的 `enable_mlgo=false`。新组的 `time.cc` 命令还直接显示 `-flto=thin`、`-g1` 和 `-Oz`。 [GN 默认工具链](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/plain/build/config/BUILDCONFIG.gn?id=93b0402cf7960845e1696727c4f23e8eee712a6f) · [插件条件](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/plain/build/config/clang/clang.gni?id=93b0402cf7960845e1696727c4f23e8eee712a6f) · [GN 及编译命令摘录](../../tools/bolt/results/task234/compiler-log-excerpts.json)
- **其他工作量变化。** 两组 GN 在三个架构上的 `build_wv` 都从 true 变为 false，Ninja 显式目标去掉 `webview_samples`，新增 `efl_webview_app` 和 `ubrowser`；`mini_browser` 仍在。旧组仅在 ARM 启用 Rust，每架构 119 条 Rust 边，新组关闭。端点 diff 还有 Ecore/Tcore 宏、Eina include 和 libvpx 使用条件、NextBrowser 和 WRT 源码差异。这些改变可影响生成文件、依赖关系和单个 TU 的工作量。仅包版本 `1.1.144-1` 相同不足以匹配。 [端点 GN 与 spec 差异](../../tools/bolt/results/task234/toolchain-and-recipe-diff.txt) · [逐步计时与目标列表](../../tools/bolt/results/task234/worker-phase-evidence.json)

## 二、六次实际工具链与 ARM ELF

旧组的表中 `SRC` 是 worker 的 `/home/abuild/rpmbuild/BUILD/chromium-efl-1.1.144`。旧日志输出 GN 与 Ninja 边摘要，保留的日志没有逐条 Clang 命令和独立的 `clang --version`。表中旧路径由该日志的 GN 参数、固定源码的路径定义及 ELF 文件和符号链接核对；x86_64 的 `cr_build_revision` 实际内容是 `llvmorg-22-init-14273-gea10026b-2`，与 `update.py` 的 revision 和 subrevision 相符，ARM 的源码配置使用 `llvm-22`，未取得历史 worker 的独立版本输出。新组在 `ninja -t commands` 中打印图实际展开的对象编译命令，使用的是 RPM 22.1.8 的 Clang（ARM 交叉驱动的底层 ELF 来自 x86_64 RPM），版本以日志安装项、RPM 标头与 ELF 身份为证。 [旧二进制、解释器及符号链接](../../tools/bolt/results/task234/old-toolchain-blob-identities.json) · [固定 Clang revision](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/plain/tools/clang/scripts/update.py?id=ddd1009452ea79f932dc850582fdaa3e9980effb) · [六个 worker 的命令和依赖行](../../tools/bolt/results/task234/compiler-log-excerpts.json)

| QB / 架构 | C++ 驱动 / lld | RPM 与依赖 |
| --- | --- | --- |
| 1243724 x86_64 | `SRC/third_party/llvm-build/Release+Asserts/bin/{clang++,ld.lld}` | Chromium 树内 ELF。GCC 14.2.0-1.14，binutils 2.43-1.14。 |
| 1243724 aarch64 | `SRC/tizen_src/buildtools/llvm-22/bin/{clang++,ld.lld}` | Chromium 树内 x86_64 ELF。qemu-accel 0.4-2.2，GCC 14.2.0-1.13，binutils 2.43-1.13。 |
| 1243724 armv7l | `SRC/tizen_src/buildtools/llvm-22/bin/{clang++,ld.lld}` | Chromium 树内 x86_64 ELF。qemu-accel 0.4-2.2，GCC 14.2.0-1.14，binutils 2.43-1.14。 |
| 1258160 x86_64 | `/usr/bin/{clang++,ld.lld}` | `clang` 和 `llvm` 22.1.8-1.9，GCC 14.2.0-1.10，binutils 2.43-1.10。 |
| 1258160 aarch64 | `/emul/usr/bin/{clang++,ld.lld}` | `clang-accel-x86_64-aarch64`、qemu-accel 0.4-1.2，目标 `clang/llvm` 22.1.8-1.9，GCC 14.2.0-1.9，binutils 2.43-1.9。 |
| 1258160 armv7l | `/emul/usr/bin/{clang++,ld.lld}` | `clang-accel-x86_64-armv7l`、qemu-accel 0.4-1.2，目标 `clang/llvm` 22.1.8-1.7，GCC 14.2.0-1.8，binutils 2.43-1.8。 |

旧 ARM 树内 `clang-22`、`lld`、`llvm-ar` 的 ELF `e_machine` 都是 x86_64，`PT_INTERP` 均为 `/emul/usr/lib64/ld-linux-x86-64.so.2`。因此它使用 qemu-accel 构建环境提供的 x86_64 执行支持，主 C/C++ 编译器来自 Chromium 自带的二进制。新组改为从 `clang-accel` RPM 取得同类 x86_64 交叉驱动。本次核查也补足了 233 中旧 ARM 编译器归属的未决项。 [旧 ARM ELF](../../tools/bolt/results/task234/old-toolchain-blob-identities.json) · [RPM 文件所属及摘要](../../tools/bolt/results/task234/ab-base-snapshots.json) · [lld 与 llvm-ar 的 RPM 归属](../../tools/bolt/results/task234/llvm-tool-rpm-owners.json)

从 Base-Dev `20261214.053025` 的三份 RPM 解出 `clang-22` 并逐个比对 `SHF_ALLOC` 节。三份 RPM 的 SHA256 与 repodata 相符。两个 ARM payload 完全相同。 [RPM 下载与校验记录](../../tools/bolt/results/task234/ab-base-elf-checks.json) · [正式 Base 快照](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261214.053025/)

| ELF | 大小（字节） | SHA256 |
| --- | ---: | --- |
| x86_64 原生 clang | 221,382,048 | `be80264cbefde5ec14e6c765683e8a245c0ab4e5a64d241529976b251fe83857` |
| aarch64 包内 x86_64 clang | 221,384,744 | `157e62936df889363eb92c6f7a7f130d5ac1547c6699de18b3cebf87515e8eb4` |
| armv7l 包内 x86_64 clang | 221,384,744 | `157e62936df889363eb92c6f7a7f130d5ac1547c6699de18b3cebf87515e8eb4` |

`.text`、`.text.cold`、`.rodata`、`.bolt.org.text` 等所有代码和只读业务数据节逐字节相同。可分配节的两个字节差异是 `.interp`（28 → 37 字节，路径增加 `/emul/usr`）和 `.dynsym`（64,938 项的 `st_shndx` 被重新编号，按节名还原后符号的所属节全部相同，其他字段相同）。两组 `e_entry` 均为 `0x8c58e80`、`e_phoff` 均为 `0x7800000`，PHDR 映射正确。因此可运行代码相同，ELF 字节差异还包括动态符号节的序号和文件布局。 [全部分配节 SHA256](../../tools/bolt/results/task234/alloc-sections.tsv) · [动态符号核对](../../tools/bolt/results/task234/dynsym-changes.json) · [程序头与入口](../../tools/bolt/results/task234/elf-program-headers.json)

## 三、日志拆解与时差归因

以下单位是秒。根准备从 worker 开始到 `%prep`，解包为 `%prep` 到 `%build`，GN 为脚本调用到 `Done. Made ...`。GN 后的差包括打印诊断和命令图查询。Ninja 为正式调用到最后一条边完成，打包从 `%install` 到 worker 完成。未列的秒数是 `%build` 到 GN、Ninja 结束到 `%install` 的间隔。Ninja 报告完成事件，日志按整秒记录。 [锚点日志行与原始 SHA256](../../tools/bolt/results/task234/worker-phase-evidence.json) · 旧 worker [x86_64](https://quickbuild.tizen.org/build/1243728)、[aarch64](https://quickbuild.tizen.org/build/1243726)、[armv7l](https://quickbuild.tizen.org/build/1243725) · 新 worker [x86_64](https://quickbuild.tizen.org/build/1258166)、[aarch64](https://quickbuild.tizen.org/build/1258165)、[armv7l](https://quickbuild.tizen.org/build/1258164)

| QB / 架构 | 总墙钟 | 根准备 | 解包 | GN | GN 后 | Ninja | 首末 CC/CXX 间隔 | 末次 CC/CXX 后的 Ninja 尾段 | 打包 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1243724 x86_64 | 8,364 | 168 | 140 | 25 | 1 | 7,590 | 7,566 | 1 | 434 |
| 1258160 x86_64 | 9,381 | 171 | 211 | 10 | 8 | 8,538 | 8,341 | 187 | 439 |
| 1243724 aarch64 | 9,173 | 249 | 381 | 39 | 1 | 7,751 | 7,673 | 1 | 745 |
| 1258160 aarch64 | 9,994 | 381 | 293 | 13 | 43 | 8,507 | 8,254 | 200 | 750 |
| 1243724 armv7l | 8,985 | 297 | 400 | 15 | 0 | 7,610 | 7,546 | 1 | 659 |
| 1258160 armv7l | 9,688 | 295 | 301 | 13 | 51 | 8,375 | 8,140 | 175 | 649 |

| QB / 架构 | Ninja 总步数 | CXX | CC | LINK | SOLINK | ACTION | AR | ASM | COPY | Rust（含 BIN、MACRO） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1243724 x86_64 | 52,193 | 38,806 | 2,056 | 31 | 8 | 8,584 | 1,932 | 128 | 648 | 0 |
| 1258160 x86_64 | 52,103 | 38,719 | 2,056 | 30 | 8 | 8,583 | 1,931 | 128 | 648 | 0 |
| 1243724 aarch64 | 52,208 | 38,838 | 1,758 | 30 | 8 | 8,555 | 1,945 | 253 | 702 | 119 |
| 1258160 aarch64 | 51,874 | 38,719 | 1,776 | 29 | 8 | 8,509 | 1,932 | 253 | 648 | 0 |
| 1243724 armv7l | 51,354 | 38,822 | 1,012 | 30 | 11 | 8,554 | 1,942 | 162 | 702 | 119 |
| 1258160 armv7l | 51,020 | 38,703 | 1,030 | 29 | 11 | 8,508 | 1,929 | 162 | 648 | 0 |

| 架构 | 秒 / 千次 CC 或 CXX，旧 → 新 | 变化 | 相邻完成间隔，旧 → 新（中位数 / P90 / P99） | Worker 后缀，旧 → 新 |
| --- | ---: | ---: | --- | --- |
| x86_64 | 185.16 → 204.56 | +10.48% | 0 / 1 / 1 → 0 / 1 / 2 秒 | 223 → 205 |
| aarch64 | 189.01 → 203.83 | +7.84% | 0 / 1 / 1 → 0 / 1 / 2 秒 | 27 → 88 |
| armv7l | 189.44 → 204.87 | +8.15% | 0 / 1 / 1 → 0 / 1 / 2 秒 | 96 → 27 |

每千步用时为首末 CC/CXX 的完成窗口除以该类边数。窗口包含并发的其他编译、链接、生成步骤与 I/O；不能推得单个 TU 的 CPU 用时。每个 worker 的主 Ninja 调用均为 `-j20`，日志均有 `on X86_64, no limit mem size`，没有可核验的物理核数、RAM 大小、CPU 型号或同期负载。 [逐步原始表与统计](../../tools/bolt/results/task234/) · [worker 摘录](../../tools/bolt/results/task234/compiler-log-excerpts.json)

| 架构 | `libchromium-impl.so` 完成，旧 → 新 | `libchromium-ewk.so` 完成，旧 → 新 | `chrome_tizen` 完成，旧 → 新 |
| --- | ---: | ---: | ---: |
| x86_64 | 7,928 → 8,943 | 7,929 → 8,625 | 7,929 → 8,725 |
| aarch64 | 8,426 → 9,243 | 8,427 → 8,916 | 8,428 → 9,017 |
| armv7l | 8,324 → 9,039 | 8,325 → 8,735 | 8,326 → 8,836 |

这里是距 worker 起点的完成时间。旧组三个架构的 `libchromium-impl.so` 都在末次 C/C++ 编译完成前链接完，新组它都在尾端最后完成。尾段长出 186、199、174 秒，表示完成顺序和关键路径发生变化。日志没有各链接边的起点或 Ninja 的 `.ninja_log`，因此无法计算大库、主二进制和 ThinLTO 后端分别运行了多久。 [大型链接的逐条完成记录](../../tools/bolt/results/task234/worker-phase-evidence.json)

- **工作量。** 新组 C/C++ 边数减少 87、101、101。按旧组平均完成速率机械折算，相当于减少约 16、19、19 秒；这个折算只计边数，代码、生成依赖、链接输入和并行调度的差异仍在。
- **工具链。** Clang、lld、资源头和部分依赖均不同。每千步完成得更慢说明观察到了吞吐差异，还缺同源同命令的 TU 计时以及各大链接边的起止，无法单列 Clang 或 lld 的贡献。PGO+BOLT clang 在 ARM 和 x86_64 的代码 SHA256 相同，排除了 ARM 加速包加载到另一份编译器代码这一解释。
- **机器。** 三架构均换了 worker。x86_64 解包多用 71 秒，aarch64 根准备多用 132 秒，armv7l 解包少用 99 秒。整包总差 +1,017、+821、+703 秒中，Ninja 阶段占 +948、+756、+765 秒；差额仍混有机器、依赖、工作量和工具链差异。各项暂时无法拆成独立的因果贡献。

## 四、可填写的 QB 对照

工程选 `Tizen-Unified-Dev`，构建类型 `Full`，逐架构使用同一配置和同一 worker 池。下面的 Base URL 与 Profile URL 都填写快照根目录，包使用完整 revision。

### 方案 A　固定新 Chromium 源码，比较批次 1 与 PGO+BOLT

共四次，按 A0、A1、A1、A0 提交。四次均使用如下 Package 与 Profile URL。

```text
Package: platform/framework/web/chromium-efl@93b0402cf7960845e1696727c4f23e8eee712a6f
Profile URL: http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Unified-Dev/tizen-unified-dev_20261127.020800
A0 Base URL: http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261210.081126
A1 Base URL: http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261214.053025
```

A0 的 x86_64 clang 为 `22.1.8-1.8`，源码 `eb27e4ff`，有 BOLT 节，正式 LLVM 日志有 BOLT PASS 且没有 `-fprofile-instr-use`。ARM 的 0.4-1.1 clang-accel 含 `/emul/usr/bin/ld.lld`，解包检查两个架构的 clang PHDR 均通过。A1 为 `22.1.8-1.9`，源码 `67192b4e`，即新 QB 使用的 PGO+BOLT 组合。A 的结果衡量两套 Tizen 发布工具链和 Base 的差异。要把差异严格收敛到 PGO，需在同一 Base 只替换同源、同配置的仅 BOLT / PGO+BOLT LLVM RPM，并核对 lld 和依赖身份。 [仅 BOLT 快照](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261210.081126/) · [BOLT 构建日志与 RPM 清单](../../tools/bolt/results/task234/ab-base-snapshots.json) · [两组 ELF 检查](../../tools/bolt/results/task234/ab-base-elf-checks.json)

### 方案 B　复现构建迁移，再做单一开关对照

| 日期组合 | Package | Profile URL | Base URL |
| --- | --- | --- | --- |
| B0 历史 bundled Clang | `platform/framework/web/chromium-efl@ddd1009452ea79f932dc850582fdaa3e9980effb` | `http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Unified-Dev/tizen-unified-dev_20261129.105146` | `http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007` |
| B1 新 Tizen LLVM | `platform/framework/web/chromium-efl@93b0402cf7960845e1696727c4f23e8eee712a6f` | `http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Unified-Dev/tizen-unified-dev_20261127.020800` | `http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261214.053025` |

B0 是 1243724 的原 Profile 和 Base，原 QB 还带有其他包覆盖。旧 Base 的 repodata 在 2026-12-15 PST 查询时返回 HTTP 404。方案 A 的两套 Base 与共用 Profile 的 manifest 和 repodata 均返回 HTTP 200。只有恢复旧快照及原有覆盖才能重放原环境。若用仍可取的 A0 Base 或用同一 Unified Profile，则把结果记为新的跨版本对比，并重新确认旧端点仍选树内工具链。这一历史对比包含源码、组件、依赖、工具链切换和 worker 综合影响。 [旧 QB 字段](https://quickbuild.tizen.org/build/1243724) · [新 QB 字段](https://quickbuild.tizen.org/build/1258160) · [历史输入收据](../../tools/bolt/results/task233/qb-inputs.json) · [快照可达性](../../tools/bolt/results/task234/qb-snapshot-availability.json)

要回答迁移本身的影响，用 `93b0402c` 的同一源码树和同一 A1 Base/Profile，只准备两份配方输入：一份保持 `_use_gbs_clang`，另一份删除这个定义以走自带工具链。QB 无法直接设项目宏，只有拿到这两个已登记的配方 revision 才能填入 `package@commit`；本次没有创建 revision。两侧固定 WebView、Rust、所有 Ninja 目标、ThinLTO、符号等级及依赖；记录两个 GN args 和 DAG 的差异，平台/功能差异须先消除。这个对照包含编译器、链接器和内置头文件一起替换的效果，PGO 的额外增益用方案 A 衡量。

**判读规则。** 每架构先核对两个重复的源码 VCS、实际 clang/lld、`-j20`、成功结果、计时边界、Ninja 计划与 worker。要求无共享增量对象缓存。将同组两次的墙钟差作为该组机器波动的观察量，只有两个组的时间范围无重叠且组间中点差明显大于两个组内差时，才报告时间方向。样本量为 2 时同时公布四个原始时间。逐阶段保留 `.ninja_log`、worker 实际核数/频率/RAM、峰值内存以及依赖安装清单，这些数据用于判断后续重复需要优先控制的因素。

## 五、代表性 Chromium TU 的本地最小对比（方案）

观察到的新组编译完成窗口每千步长 7.8–10.5%，可用同源 TU 测量区分以下原因。229 的 Base-Dev B1/B3 分别为 152,530,880 / 221,382,048 字节，可直接用于这组配对。 [Base-Dev 编译时间与编译器大小](229_weekend.md) · [单核测量规程](168_benchmark_controlled.md)

| 假设 | 可验证的现象 |
| --- | --- |
| B3 文件和文本更大，进程启动或页访问成本增加 | 短 C/C++ 路径、相同的只预处理命令与长 TU 分开；记录首次和预热后 CPU、墙钟、主要/次要缺页和 RSS。 |
| Blink、V8 和 Dawn 等代码的模板及生成头会产生与训练输入不同的热点 | 从实际图选 Blink/V8、Skia/Dawn 等 8–12 个长 TU，以及 3 个短 TU；按 TU 看 CPU 比，并在必要时对相同 argv 附加 Clang `-ftime-trace` 作诊断。 |
| worker 内存压力、挂载或负载变化 | 同核单线程、每轮换顺序；记录 MemAvailable、缺页、频率、RSS。单独复测大内存 TU。 |
| 最终 ThinLTO 链接关键路径不同 | 若需要链接验证，另取两边一致的链接输入，保留对应 `.ninja_log`。叶子 TU 本身不能验证 lld 链接。 |

准备 `93b0402c` 的精确源码、A1 的 x86_64 构建依赖和 sysroot、相同 GN args、选中规则使用的响应文件及 `out/.../gen` 头文件（含 Blink/V8 生成物）。优先从成功构建保留这些文件；只有在缺失时才为选中边生成必要依赖。先按 **20–40 GiB** 作为源码、生成头、两套私有 clang 根及临时对象的工作额度；拿到 tarball 和生成头清单后按解包实量调整，额度未实测。每个 TU 的 argv 来自固定图，保持 sysroot、资源头内容、宏、PCH/模块缓存、ThinLTO 模式与工作目录一致，仅切换 B1/B3 编译器；输出写入固定路径。按 168 规程固定一个 P 核、预热一轮、正式五轮交替，记录 user+sys、墙钟、峰值 RSS 和 SHA256，以同轮同 TU 的配对比做几何均值与 bootstrap。任一对象不同即停止性能判读并记录首个差异。本任务只完成源码、日志和 RPM 的只读核查。
