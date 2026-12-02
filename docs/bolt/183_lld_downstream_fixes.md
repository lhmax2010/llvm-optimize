# Tizen-Base-Toolchain 的 LLD 下游修复核对

## 结论

截至 2026-12-01，**libtirpc、elfutils、zlib、ncurses 的修复已合入 `tizen_base`，QB 1245482 固定的是修复前的源码**，四个包均属 **(a)**。**keyutils 属 (b)**，Gerrit 361324 最新为 PS6、状态为 `NEW`。官方发布中已经出现成功的 keyutils RPM，实际使用的是同一变更的 **PS3**，发布清单和 RPM 的 Git 来源一致。五个包都已找到 Tizen 修复，没有只归 (c) 或 (d) 的包。 [Gerrit 361324](https://review.tizen.org/gerrit/c/platform/upstream/keyutils/+/361324) · [QB 1245482 概览](https://quickbuild.tizen.org/build/1245482/overview) · [QB manifest](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/manifest/tizen-base-toolchain_20261201.151449_standard.xml)

**含 361624 PS7 的官方快照 `20261127.122133` 中，五个包在三个架构都实际重建成功。** 这些构建用了 Clang 22.1.8，构建根的 release 为 2.2 或 2.3。**公开 `latest`（`20261201.012629`）中，elfutils、zlib、ncurses 三架构用 3.1 重建成功，libtirpc 和 keyutils 三架构沿用上次快照的字节完全相同的 RPM。** `latest` 的 LLVM 同样默认用 LLD，LLVM 源码来自一条不包含 PS7 的提交链。 [PS7 快照](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/) · [公开 latest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/latest/)

## 发布身份与默认链接器

| 公开产物 | LLVM 与 clang，三架构 | LLVM 源码及默认链接器证据 |
| --- | --- | --- |
| `tizen-base-toolchain_20261127.122133` | `22.1.8-2.3` | manifest 和 x86_64 两个 RPM 的 `VCS` 均为 `de305f2c4de2721c7aeb5a677cd0ee32c3be505c`，即 361624 PS7。CMake 日志分别在 x86_64 第 753、aarch64 第 472、armv7l 第 471 行记录 `-DCLANG_DEFAULT_LINKER=lld`。 |
| `tizen-base-toolchain_20261201.012629`，公开 `latest` | `22.1.8-3.1` | manifest 和 x86_64 两个 RPM 的 `VCS` 均为 `3bf2e511e562a4b434ebe0cfffc84fb694c897f5`（363353 PS2）。Gerrit 父链为 `3bf2e511 → 2c661e1c`（362074 PS1）`→ 61ef5d31`。PS7 的父提交为 `f346dd75`（362074 PS2）。三个 LLVM 日志分别在第 434、446、448 行记录 `-DCLANG_DEFAULT_LINKER=lld`。 |

两份发布的 x86_64 RPM 文件清单都显示 `/usr/bin/ld.lld` 和 `/usr/bin/lld` 由 `llvm` 提供，`/usr/bin/clang-22` 由 `clang` 提供。发布目录的日期是快照 ID，Gerrit 合入时间和 Tizen-Base Submit Request 接收时间是独立的事件。361624 于 11 月 26 日 04:17:34 PST 在 Gerrit 合入，12 月 1 日 02:29:37 PST 获 Tizen-Base 接收；较早的公开快照已经使用同一 PS7 提交。 [PS7 manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/manifest/tizen-base-toolchain_20261127.122133_standard.xml) · [latest manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/manifest/tizen-base-toolchain_20261201.012629_standard.xml) · [公开 snapshots 索引](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/) · [daily releases 索引](https://download.tizen.org/releases/daily/TIZEN/Tizen/Tizen-Base-Toolchain/) · [361624](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/361624) · [362074](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/362074) · [363353 PS2](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363353/2)

| LLVM 日志 | x86_64 | aarch64 | armv7l |
| --- | --- | --- | --- |
| PS7 快照 | [L753][p-llvm-x86_64] | [L472][p-llvm-aarch64] | [L471][p-llvm-armv7l] |
| 公开 latest | [L434][l-llvm-x86_64] | [L446][l-llvm-aarch64] | [L448][l-llvm-armv7l] |

## 三架构重建与产物

每格依次给出 worker 启动时间（PST）、产出包的 version-release、日志中安装的 clang 和 llvm RPM 的共同 release，以及原始日志。两份快照均为标准构建。用 worker 首行判断实际编译时间，用日志的 `Wrote:` 和发布 RPM 的 `SOURCERPM`、`VCS` 核对产物。ncurses 取 `libncurses6` 的 RPM 头部，elfutils 取 `libelf`，keyutils 取 `libkeyutils`。表中的工具链 release 指构建根里的 RPM，ARM 另外有 clang-accel，见下文。

### 含 PS7 的快照 `20261127.122133`

| 包 | x86_64 | aarch64 | armv7l |
| --- | --- | --- | --- |
| libtirpc | 重建成功 11-27 16:57:08 / `1.3.3-2.1` / `22.1.8-2.3` [L179、L361][p-libtirpc-x86_64] | 重建成功 11-27 12:35:09 / `1.3.3-2.1` / `22.1.8-2.3` [L195、L383][p-libtirpc-aarch64] | 重建成功 11-27 12:48:13 / `1.3.3-2.1` / `22.1.8-2.3` [L190、L378][p-libtirpc-armv7l] |
| elfutils | 重建成功 11-27 13:00:33 / `0.189-2.3` / `22.1.8-2.2` [L180、L910][p-elfutils-x86_64] | 重建成功 11-27 09:02:54 / `0.189-2.3` / `22.1.8-2.2` [L196、L933][p-elfutils-aarch64] | 重建成功 11-27 08:07:33 / `0.189-2.3` / `22.1.8-2.2` [L191、L927][p-elfutils-armv7l] |
| keyutils | 重建成功 11-27 16:51:26 / `1.6.3-2.1` / `22.1.8-2.3` [L176、L366][p-keyutils-x86_64] | 重建成功 11-27 11:38:42 / `1.6.3-2.1` / `22.1.8-2.3` [L192、L389][p-keyutils-aarch64] | 重建成功 11-27 11:49:51 / `1.6.3-2.1` / `22.1.8-2.3` [L187、L384][p-keyutils-armv7l] |
| zlib | 重建成功 11-27 16:45:05 / `1.3.1-2.6` / `22.1.8-2.3` [L176、L366][p-zlib-x86_64] | 重建成功 11-27 09:26:08 / `1.3.1-2.3` / `22.1.8-2.2` [L192、L388][p-zlib-aarch64] | 重建成功 11-27 11:12:44 / `1.3.1-2.5` / `22.1.8-2.3` [L187、L383][p-zlib-armv7l] |
| ncurses | 重建成功 11-27 12:59:26 / `6.6-3.4` / `22.1.8-2.2` [L174、L406][p-ncurses-x86_64] | 重建成功 11-27 09:01:57 / `6.6-3.4` / `22.1.8-2.2` [L190、L428][p-ncurses-aarch64] | 重建成功 11-27 11:12:44 / `6.6-3.6` / `22.1.8-2.3` [L185、L426][p-ncurses-armv7l] |

### 公开 latest `20261201.012629`

| 包 | x86_64 | aarch64 | armv7l |
| --- | --- | --- | --- |
| libtirpc | 沿用 11-27 16:57:08 / `1.3.3-2.1` / `22.1.8-2.3` [L179、L361][l-libtirpc-x86_64] | 沿用 11-27 12:35:09 / `1.3.3-2.1` / `22.1.8-2.3` [L195、L383][l-libtirpc-aarch64] | 沿用 11-27 12:48:13 / `1.3.3-2.1` / `22.1.8-2.3` [L190、L378][l-libtirpc-armv7l] |
| elfutils | 重建成功 11-30 22:35:12 / `0.189-2.4` / `22.1.8-3.1` [L171、L906][l-elfutils-x86_64] | 重建成功 11-30 19:54:27 / `0.189-2.4` / `22.1.8-3.1` [L196、L933][l-elfutils-aarch64] | 重建成功 11-30 19:37:34 / `0.189-2.4` / `22.1.8-3.1` [L191、L927][l-elfutils-armv7l] |
| keyutils | 沿用 11-27 16:51:26 / `1.6.3-2.1` / `22.1.8-2.3` [L176、L366][l-keyutils-x86_64] | 沿用 11-27 11:38:42 / `1.6.3-2.1` / `22.1.8-2.3` [L192、L389][l-keyutils-aarch64] | 沿用 11-27 11:49:51 / `1.6.3-2.1` / `22.1.8-2.3` [L187、L384][l-keyutils-armv7l] |
| zlib | 重建成功 11-30 22:22:10 / `1.3.1-2.7` / `22.1.8-3.1` [L167、L362][l-zlib-x86_64] | 重建成功 11-30 19:19:59 / `1.3.1-2.4` / `22.1.8-3.1` [L192、L388][l-zlib-aarch64] | 重建成功 11-30 19:11:46 / `1.3.1-2.6` / `22.1.8-3.1` [L187、L383][l-zlib-armv7l] |
| ncurses | 重建成功 11-30 22:22:10 / `6.6-3.5` / `22.1.8-3.1` [L162、L402][l-ncurses-x86_64] | 重建成功 11-30 19:18:40 / `6.6-3.5` / `22.1.8-3.1` [L190、L428][l-ncurses-aarch64] | 重建成功 11-30 19:08:08 / `6.6-3.7` / `22.1.8-3.1` [L185、L426][l-ncurses-armv7l] |

两份快照在这 15 个包／架构组合中均有成功日志和已发布 RPM。`latest` 的 libtirpc 和 libkeyutils 每架构 RPM 的 SHA256 与前一快照逐个相同，worker 启动时间也完全相同。RPM 头的 `BUILDTIME` 为 0，因此重建时间来自 worker 日志。 [PS7 x86_64 RPM 索引][p-rpms] · [latest x86_64 RPM 索引][l-rpms]

### 是否实际经过 LLD

- keyutils 的 x86_64 日志在第 366 行运行 Clang 生成 `libkeyutils.so`，使用 `version.lld.lds`。紧接的第 367–371 行由 `ld.lld` 报出符号版本重分配警告，随后正常写出 RPM。这直接证明 PS3 在该构建中经过 LLD。ARM 两个架构同样使用 `version.lld.lds`，成功日志未打印链接器版本。 [x86_64 L366–371][p-keyutils-x86_64] · [aarch64 L389][p-keyutils-aarch64] · [armv7l L384][p-keyutils-armv7l]
- libtirpc 的 Clang 分支传入 `-Wl,--undefined-version`，共享库和 RPM 生成成功。elfutils 启用 `TIZEN_USE_LLD=1`，构建新版版本脚本对应的 `libelf.so`。zlib 的共享库探针通过，Clang 驱动实际链接了 `libz.so.1.3.1`。ncurses 去除 `--hash-size=8599` 后 C 编译器链接探针通过，随后成功打包。这些日志的链接步骤与发布的默认 LLD 设置吻合。成功日志没有逐条展开 Clang 子进程的 `ld.lld` 路径或 `--version`，因此这些包记为**按驱动参数、构建根和发布配置推定使用 LLD**。libtool 输出的 `checking if the linker (/usr/bin/ld) is GNU ld` 是对独立 `ld` 的探测，不能把它当成该次 Clang 链接实际用了 GNU ld。 [libtirpc L361、L463][p-libtirpc-x86_64] · [elfutils L395、L552、L910][p-elfutils-x86_64] · [zlib L366、L417][p-zlib-x86_64] · [ncurses L402][l-ncurses-x86_64]
- ARM 日志另外安装 `clang-accel-x86_64-<arch>`。PS7 快照是 0.4-2.1，`latest` 新重建的三包是 0.4-2.2。表中记录的是日志选定的 native RPM release，日志未单独打印加速包装器内部 clang/LLD 的版本。抽检发布的共享库也未保留可直接读取链接器版本的 `.comment`。 [PS7 ARM 例 L124、L192–196][p-libtirpc-aarch64] · [latest ARM 例 L122、L193–197][l-elfutils-aarch64]

- 加速包的组装日志可进一步区分发布时产出的版本与包构建时消费的版本。两个 ARM 目标的 qemu-accel 在 PS7 快照用 x86_64 Clang/LLVM 22.1.8-2.3 组装 0.4-2.2，在 `latest` 用 22.1.8-3.1 组装 0.4-2.3。后者组装开始于 12 月 1 日 00:08 PST，晚于该轮三个 ARM 下游包的构建启动时间。下游日志记录的是前一版 0.4-2.2。 [PS7 aarch64 L204、L208、L3255][p-accel-aarch64] · [PS7 armv7l L204、L208、L3259][p-accel-armv7l] · [latest aarch64 L186、L198、L3346][l-accel-aarch64] · [latest armv7l L186、L198、L3343][l-accel-armv7l]

## QB 1245482 与 Gerrit

下表的 Git 提交来自 QB manifest，以及两份公开快照的 manifest 和逐架构 RPM `VCS`。两个公开快照对这五个包使用了相同的源码提交。合入时间以 Gerrit 的 `Change has been successfully merged` 事件为准，均为 PST。 [QB manifest](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/manifest/tizen-base-toolchain_20261201.151449_standard.xml)

| 包 | 1245482 的旧源码 | 两份公开快照的源码 | Gerrit 变更及原因 | 归类 |
| --- | --- | --- | --- | --- |
| libtirpc | `7623cb042a74f4dfb2d3fe0dc4db0cf3863dd3f0` | `5d861c14acf85d4e329a83f1f962b84818bc35ad` | [361320](https://review.tizen.org/gerrit/c/platform/upstream/libtirpc/+/361320) · `MERGED` · `tizen_base` · 11-27 04:26:56。*libtirpc: allow optional versioned exports with LLD*。Clang 分支对可选符号启用 `-Wl,--undefined-version`（spec L41）。 | **(a)** |
| elfutils | `77b87fd50b902cca923f936fc1d4b406609aeb08` | `0c7a6942cca404d1a35a3f94f3fe00de589fa5c2` | [361323](https://review.tizen.org/gerrit/c/platform/upstream/elfutils/+/361323) · `MERGED` · `tizen_base` · 11-27 04:31:08。*elfutils: select a compatible libelf version map for LLD*。Clang 分支启用独立的 libelf map，省去无实现的 `elf_scncnt`（spec L96）。 | **(a)** |
| keyutils | `16e6e0a9032eff0090b9a677aa595fdee01788eb` | `0a9e43517f714749ef64c40865789ce6a78d6707`（PS3） | [361324](https://review.tizen.org/gerrit/c/platform/upstream/keyutils/+/361324) · `NEW` · `tizen_base` · 无合入时间。*keyutils: adapt the RPM version script for LLD*。当前 PS6 为 `cff56ce20c494f2728bb1da606c75230a54cefb5`。PS3 随源码提供裁剪后的 map，PS6 改为 RPM 构建时生成，并用 `llvm-nm` 检查两个被裁剪的符号确实没有定义（spec L40–71）。两个公开快照的验证覆盖 [PS3](https://review.tizen.org/gerrit/c/platform/upstream/keyutils/+/361324/3)。 | **(b)** |
| zlib | `76eff23cff0a4dfd320fea8ee5884e758c8c74f4` | `219215ee07b73248974208b8c4c3f79a7af20ac6` | [361329](https://review.tizen.org/gerrit/c/platform/upstream/zlib/+/361329) · `MERGED` · `tizen_base` · 11-29 15:50:25。*zlib: pass LLD flags to the shared-library probe*。把 `--undefined-version` 等 Clang 链接参数传入共享库探针（spec L82–83，`configure` 探针）。 | **(a)** |
| ncurses | `22e6dddb796bbfadc7ef046268c043d9d51ab40d` | `2423b921796e13a54e57ddd99b618d908cb9ff01` | [361325](https://review.tizen.org/gerrit/c/platform/upstream/ncurses/+/361325) · `MERGED` · `tizen_base` · 11-29 15:50:14。*ncurses: support the Clang/LLD build environment*。Clang 分支移除 GNU ld 的 `--hash-size=8599`，同时移除 Clang 打包分支 tar 解包选项里的 `-s`（两处均在 spec）。 | **(a)** |

只读 Gerrit SSH 查询逐包检索 `project:platform/upstream/<包> after:2026-10-01`，未限定分支。另核对 `tizen_base` 的实时 ref。四项合入修复的提交就是各自包的分支头，keyutils 分支头仍是 `16e6e0a9`。Gerrit 361320 和 361323 的 Tizen-Base Submit Request 分别在 12 月 1 日 02:29:40 和 02:29:42 接收。其他直接相关的记录如下。

- [361489](https://review.tizen.org/gerrit/c/platform/upstream/libtirpc/+/361489) · *libtirpc: restore optional exports for lld* · `MERGED` · `sandbox/lhmax2025/lld` · 11-12 22:34:48。这条记录是独立分支上的可选导出修复。
- [361326](https://review.tizen.org/gerrit/c/platform/upstream/ncurses/+/361326) · *ncurses: drop tar -s from the %install copy* · `ABANDONED` · `tizen_base` · 11-17 03:32:36 废弃。Gerrit 说明该安装改动已并入 361325。
- [359796](https://review.tizen.org/gerrit/c/platform/upstream/ncurses/+/359796) · *Apply PIE compile option to ncurses programs* · `MERGED` · `tizen_base` · 11-01 21:33:29。[359960](https://review.tizen.org/gerrit/c/platform/upstream/ncurses/+/359960) · *Fix python3 build failure caused by -pie leak in ncurses .pc files* · `MERGED` · `tizen_base` · 11-02 17:59:24。两项分别处理 PIE 应用范围与 `.pc` 的 `-pie` 泄漏。此次 QB 探针对应的是 361325 的 Clang 链接参数变更。

### 1245482 的原始日志

| 包 | 失败与依据 |
| --- | --- |
| libtirpc | 三架构均在版本脚本中对 `cbc_crypt` 报 `symbol not defined`。 [x86_64 L1668][q-libtirpc-x86_64] · [aarch64 L1690][q-libtirpc-aarch64] · [armv7l L1685][q-libtirpc-armv7l] |
| elfutils | x86_64 链接 `libelf.so` 时，LLD 对 `elf_scncnt` 报 `symbol not defined`。 [L903][q-elfutils-x86_64] |
| keyutils | x86_64 链接共享库时，`keyctl_restrict` 和 `keyctl_dh_compute_kdf_alloc` 在版本脚本中有条目而无定义。 [L361–362][q-keyutils-x86_64] |
| zlib | x86_64 的探针先打印 `No shared library support; try without defining CC and CFLAGS`，之后共享链接对 `z_errmsg` 的 `R_X86_64_PC32` 重定位报 `recompile with -fPIC`。361329 和上游 1.4 针对前置探针误判。 [L358、L537][q-zlib-x86_64] |
| ncurses | x86_64 的 `LDFLAGS` 包含 `--hash-size=8599`，后续探针报 `C compiler cannot create executables`。公开失败日志没有探针的 `config.log`，直接拒绝该参数的原文未公开。361325 的改动与成功日志中的配置结果形成对照。 [L373、L390、L406][q-ncurses-x86_64] |

QB 的另外八个 ARM 成功组合也按 worker 日志复核。elfutils、zlib、ncurses 在两个 ARM 架构确实在 QB 本轮构建成功，分别产出 `0.189-1.13`、`1.3.1-1.15`、`6.6-2.10`，构建根选用 22.1.8-2.2。keyutils 两个 ARM 架构都沿用 11 月 17 日的 `1.6.3-1.1`，原构建选择的是 clang 22.1.8-1.6。以上八个组合的 RPM release 均与公开快照的修复版不同。 [elfutils aarch64 L6、L2302][q-elfutils-aarch64] · [elfutils armv7l L6、L2296][q-elfutils-armv7l] · [zlib aarch64 L6、L824][q-zlib-aarch64] · [zlib armv7l L6、L819][q-zlib-armv7l] · [ncurses aarch64 L6、L51939][q-ncurses-aarch64] · [ncurses armv7l L6、L51936][q-ncurses-armv7l] · [keyutils aarch64 L6][q-keyutils-aarch64] · [keyutils armv7l L6][q-keyutils-armv7l]

## 上游修复与版本差距

| 包 | Tizen 当前源码版本 | 同一错误的上游结论 |
| --- | --- | --- |
| libtirpc | 1.3.3 | `7cea8ad66aecc21e6caae330b5d31075af399193`（*Add conditional version script support*），首个正式包含版本为 **1.3.7**。按配置只把启用的 DES、RPCDB、GSS 符号写进版本脚本，直接覆盖 `cbc_crypt` 这类可选导出。Tizen 1.3.3 的修复保留现有脚本，并给 Clang 链接加入 `--undefined-version`。 [上游提交](https://git.linux-nfs.org/?p=steved/libtirpc.git;a=commit;h=7cea8ad66aecc21e6caae330b5d31075af399193) · [维护者讨论](https://sourceforge.net/p/libtirpc/mailman/message/59224512/) · [1.3.7 发布](https://sourceforge.net/projects/libtirpc/files/libtirpc/1.3.7/) |
| elfutils | 0.189 | `09e61a65953ed814d9e970f7f9ffb9c2d8cda477`（*libelf: Remove elf_scncnt from libelf.map*），首发 **0.190**，Tizen 仍为前一版 0.189。上游移除无实现的条目，Tizen 0.189 仅为 Clang 构建切换到裁剪后的独立 map。 [上游提交](https://sourceware.org/git/?p=elfutils.git;a=commit;h=09e61a65953ed814d9e970f7f9ffb9c2d8cda477) · [0.190 发布公告](https://sourceware.org/pipermail/elfutils-devel/2023q4/006624.html) |
| keyutils | 1.6.3 | 上游最新标签为 **v1.6.3**（`cb3bb194cca88211cbfcdde2f10c0f43c3fb8ec3`），和 Tizen 同版本。该标签和查到的上游 development map 仍含两个条目，在所查源码没有相应实现；未查到去除这两个条目或添加相应实现的上游修复，首修版本无从确认。 [v1.6.3 版本脚本](https://git.kernel.org/pub/scm/linux/kernel/git/dhowells/keyutils.git/tree/version.lds?h=v1.6.3) · [上游 development 版本脚本](https://kernel.googlesource.com/pub/scm/linux/kernel/git/dhowells/keyutils/+/refs/heads/development/version.lds) |
| zlib | 1.3.1 | `6ddc2d07ba96acf36e84169de1c1314df485a65a`（*Fix configure when using zlib.map with some linkers.*），首发 **1.4**，中间隔有 1.3.2。上游在探针失败后加 `--undefined-version` 重试。同版的 `67ebacb61f15fceeb8638546eb54a899edd54341` 补充 `--solo` 处理；Tizen QB 用 `--shared`，其同因修复是前一条。 [上游探针提交](https://github.com/madler/zlib/commit/6ddc2d07ba96acf36e84169de1c1314df485a65a) · [上游 solo 提交](https://github.com/madler/zlib/commit/67ebacb61f15fceeb8638546eb54a899edd54341) · [1.4 发布](https://github.com/madler/zlib/releases/tag/v1.4) |
| ncurses | 6.6 | 上游正式版本同为 **6.6**。检查发布说明和截至 2026-11-28 的上游变更日志，未找到修正该 Tizen spec 的 `--hash-size=8599` 或 `gnutar -xpsSf` 的对应上游提交。前者由 Tizen spec 注入，已在 361325 的 Clang 分支移除。未找到可核实的同类首修版本。 [6.6 发布公告](https://invisible-island.net/ncurses/announce-6.6.html) · [上游 NEWS](https://invisible-island.net/ncurses/NEWS.html) |

[l-elfutils-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/aarch64/succeeded/elfutils.buildlog.txt
[l-elfutils-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/armv7l/succeeded/elfutils.buildlog.txt
[l-elfutils-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/x86_64/succeeded/elfutils.buildlog.txt
[l-keyutils-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/aarch64/succeeded/keyutils.buildlog.txt
[l-keyutils-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/armv7l/succeeded/keyutils.buildlog.txt
[l-keyutils-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/x86_64/succeeded/keyutils.buildlog.txt
[l-libtirpc-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/aarch64/succeeded/libtirpc.buildlog.txt
[l-libtirpc-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/armv7l/succeeded/libtirpc.buildlog.txt
[l-libtirpc-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/x86_64/succeeded/libtirpc.buildlog.txt
[l-llvm-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/aarch64/succeeded/llvm.buildlog.txt
[l-llvm-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/armv7l/succeeded/llvm.buildlog.txt
[l-llvm-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt
[l-ncurses-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/aarch64/succeeded/ncurses.buildlog.txt
[l-ncurses-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/armv7l/succeeded/ncurses.buildlog.txt
[l-ncurses-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/x86_64/succeeded/ncurses.buildlog.txt
[l-rpms]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/repos/standard/packages/x86_64/
[l-zlib-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/aarch64/succeeded/zlib.buildlog.txt
[l-zlib-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/armv7l/succeeded/zlib.buildlog.txt
[l-zlib-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/x86_64/succeeded/zlib.buildlog.txt
[p-elfutils-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/aarch64/succeeded/elfutils.buildlog.txt
[p-elfutils-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/armv7l/succeeded/elfutils.buildlog.txt
[p-elfutils-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/x86_64/succeeded/elfutils.buildlog.txt
[p-keyutils-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/aarch64/succeeded/keyutils.buildlog.txt
[p-keyutils-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/armv7l/succeeded/keyutils.buildlog.txt
[p-keyutils-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/x86_64/succeeded/keyutils.buildlog.txt
[p-libtirpc-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/aarch64/succeeded/libtirpc.buildlog.txt
[p-libtirpc-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/armv7l/succeeded/libtirpc.buildlog.txt
[p-libtirpc-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/x86_64/succeeded/libtirpc.buildlog.txt
[p-llvm-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/aarch64/succeeded/llvm.buildlog.txt
[p-llvm-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/armv7l/succeeded/llvm.buildlog.txt
[p-llvm-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt
[p-ncurses-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/aarch64/succeeded/ncurses.buildlog.txt
[p-ncurses-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/armv7l/succeeded/ncurses.buildlog.txt
[p-ncurses-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/x86_64/succeeded/ncurses.buildlog.txt
[p-rpms]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/repos/standard/packages/x86_64/
[p-zlib-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/aarch64/succeeded/zlib.buildlog.txt
[p-zlib-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/armv7l/succeeded/zlib.buildlog.txt
[p-zlib-x86_64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/x86_64/succeeded/zlib.buildlog.txt
[q-elfutils-x86_64]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/x86_64/failed/elfutils.buildlog.txt
[q-keyutils-x86_64]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/x86_64/failed/keyutils.buildlog.txt
[q-libtirpc-aarch64]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/aarch64/failed/libtirpc.buildlog.txt
[q-libtirpc-armv7l]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/armv7l/failed/libtirpc.buildlog.txt
[q-libtirpc-x86_64]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/x86_64/failed/libtirpc.buildlog.txt
[q-ncurses-x86_64]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/x86_64/failed/ncurses.buildlog.txt
[q-zlib-x86_64]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/x86_64/failed/zlib.buildlog.txt
[p-accel-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt
[l-accel-aarch64]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-aarch64.buildlog.txt
[q-elfutils-aarch64]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/aarch64/succeeded/elfutils.buildlog.txt
[q-keyutils-aarch64]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/aarch64/succeeded/keyutils.buildlog.txt
[q-ncurses-aarch64]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/aarch64/succeeded/ncurses.buildlog.txt
[q-zlib-aarch64]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/aarch64/succeeded/zlib.buildlog.txt
[p-accel-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt
[l-accel-armv7l]: https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.012629/builddata/buildlogs/standard/x86_64/succeeded/qemu-accel-armv7l.buildlog.txt
[q-elfutils-armv7l]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/armv7l/succeeded/elfutils.buildlog.txt
[q-keyutils-armv7l]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/armv7l/succeeded/keyutils.buildlog.txt
[q-ncurses-armv7l]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/armv7l/succeeded/ncurses.buildlog.txt
[q-zlib-armv7l]: https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261201.151449/builddata/buildlogs/standard/armv7l/succeeded/zlib.buildlog.txt
