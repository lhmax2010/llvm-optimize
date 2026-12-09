# 209 · 按工具链选择 Clang PGO/BOLT profile

**结论。** Base、Base-X、Base-SC、Base-ASAN、Base-X-ASAN、Base-Test 的公开 x86_64 LLVM 构建均与 D 不一致。按新规则，六个项目的 `_toolchain` 未定义时均会选择 D。未加项目排除逻辑。发布提交 `5f5d5f510181ae55115c762cd4e2204ea512d282`，READY `7363bc788d9e1aee9da404bc8f44b20c7d6b1bc0`，合并 READY 的上传提交 `06de4ccbf3bfed918a932fa54183a3570a3437d8`。六个项目的差异待用户裁决，尚未执行 QB 分支更新或临时发布分支删除。本地 QB 目标 head 为 `02700c69a19afcd5b3ae0fb3a3fb3d75318f9f8a`。 本次 QB 参数为 Toolchain 快照 `tizen-base-toolchain_20261127.122133` + Gerrit 361324，以及 Base-Dev 快照 `tizen-base-dev_20261127.025007` + patchelf 364303（`3839c407bf2f72fe61d999508515838160235197`）。

## 六个项目的影响

采用各项目公开目录中可访问的最新快照及其 x86_64 LLVM 成功构建日志。编译器与链接器身份来自 CMake 探测，版本和 release 来自同一日志的构建根安装记录。表内 LLD 随 `llvm` RPM 提供，GNU ld 随 binutils 提供。三个较早的项目用历史日志说明已观测的构建环境。它们没有验证过以本候选构建，也没有实测 stale 数值。 [快照目录](https://download.tizen.org/snapshots/TIZEN/Tizen/) · [依赖原文及行号、完整 CMake 参数和差异](../../tools/bolt/results/task209/project-impact.json) · [项目识别核对](199_project_identity.md)

| 项目 | 快照及 LLVM 源码提交 | 实际编译器 / 链接器 | GCC / binutils / glibc / libstdc++ | CMake / Ninja 或 Make / Python | 与 D 的比较 |
| --- | --- | --- | --- | --- | --- | --- |
| Base-Dev | `tizen-base-dev_20261127.025007` · `de305f2c4de2` | Clang 22.1.8-1.11 / LLD（llvm 22.1.8-1.11） | 14.2.0-1.13 / 2.43-1.13 / 2.40-1.14 / 14.2.0-1.13 | 3.31.2-1.13 / Ninja 1.13.1-1.12 / 3: 3.14.10-1.5，base 3.14.10-1.6 | 比较基准。Clang 22.1.8、LLD、Ninja、ThinLTO、混合链接、`-O3`。 [日志](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt) · [manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261127.025007/builddata/manifest/tizen-base-dev_20261127.025007_standard.xml) |
| Base | `tizen-base_20261205.142324` · `d690b3a182db` | Clang 22.1.8-9.3 / LLD（llvm 22.1.8-9.3） | 14.2.0-4.56 / 2.43-3.56 / 2.40-18.5 / 14.2.0-4.56 | 3.31.2-1.119 / Ninja 1.13.1-2.20 / 3: 3.14.10-2.11，base 3.14.10-2.8 | 不一致。日志中显式 CMake `-D` 与 D 相同，bootstrap Clang/LLVM 及其他包的 release 不同。 [日志](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base/tizen-base_20261205.142324/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt) · [manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base/tizen-base_20261205.142324/builddata/manifest/tizen-base_20261205.142324_standard.xml) |
| Base-X | `tizen-base-x_20261202.000053` · `de305f2c4de2` | Clang 22.1.8-3.2 / LLD（llvm 22.1.8-3.2） | 14.2.0-1.29 / 2.43-1.29 / 2.40-2.22 / 14.2.0-1.29 | 3.31.2-1.30 / Ninja 1.13.1-2.14 / 3: 3.14.10-2.6，base 3.14.10-2.5 | 不一致。日志中显式 CMake `-D` 与 D 相同，bootstrap Clang/LLVM 及其他包的 release 不同。 [日志](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-X/tizen-base-x_20261202.000053/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt) · [manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-X/tizen-base-x_20261202.000053/builddata/manifest/tizen-base-x_20261202.000053_standard.xml) |
| Base-SC | `tizen-base-sc_20261007.051001` · `cb67996861d0` | Clang 22.1.8-1.4 / LLD（llvm 22.1.8-1.4） | 14.2.0-1.5 / 2.43-1.5 / 2.40-1.5 / 14.2.0-1.5 | 3.31.2-1.5 / Ninja 1.13.1-1.5 / 3: 3.14.2-1.5，base 3.14.2-1.5 | 不一致。Clang/LLVM 等包的 release 不同。仍用 ThinLTO 和 LLD，关闭 LLVM/Clang dylib 链接，未设 `TIZEN_HYBRID_LINK`，编译和链接 flags 不同。 [日志](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-SC/tizen-base-sc_20261007.051001/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt) · [manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-SC/tizen-base-sc_20261007.051001/builddata/manifest/tizen-base-sc_20261007.051001_standard.xml) |
| Base-ASAN | `tizen-base-asan_20241028.001948` · `043cffcae527` | GCC 9.2.0-1.51 / GNU ld（binutils 2.33.1-1.62） | 9.2.0-1.51 / 2.33.1-1.62 / 2.30-2.20 / 9.2.0-1.51 | 3.25.2-7.2 / Make 4.3-1.60 / 3: 3.12.0-1.3，base 3.12.0-1.20，2: 2.7.18-1.63 | 不一致。历史 LLVM 17.0.6 构建使用 GCC 和 Make，无 ThinLTO，项目列表及目标架构不同。 [日志](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-ASAN/tizen-base-asan_20241028.001948/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt) · [manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-ASAN/tizen-base-asan_20241028.001948/builddata/manifest/tizen-base-asan_20241028.001948_standard.xml) |
| Base-X-ASAN | `tizen-base-x-asan_20250924.111414` · `c97476acc22f` | GCC 14.2.0-5.1 / GNU ld（binutils 2.43-1.24） | 14.2.0-5.1 / 2.43-1.24 / 2.40-2.4 / 14.2.0-5.1 | 3.31.2-1.21 / Make 4.4.1-1.20 / 3: 3.13.1-1.1，base 3.13.1-1.21 | 不一致。历史 LLVM 19.1.4 构建使用 GCC 和 Make，无 ThinLTO，项目列表及目标架构不同。 [日志](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-X-ASAN/tizen-base-x-asan_20250924.111414/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt) · [manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-X-ASAN/tizen-base-x-asan_20250924.111414/builddata/manifest/tizen-base-x-asan_20250924.111414_standard.xml) |
| Base-Test | `tizen-base-test_20230914.120613` · `0245a0d6448c` | GCC 9.2.0-1.10 / GNU ld（binutils 2.33.1-1.12） | 9.2.0-1.10 / 2.33.1-1.12 / 2.30-1.9 / 9.2.0-1.10 | 3.25.2-1.12 / Make 4.3-1.11 / 3: 3.11.2-1.3，base 3.11.2-1.11，2: 2.7.18-1.12 | 不一致。历史 LLVM 10.0.0 构建使用 GCC 和 Make，无 ThinLTO，项目列表及目标架构不同。 [日志](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Test/tizen-base-test_20230914.120613/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt) · [manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Test/tizen-base-test_20230914.120613/builddata/manifest/tizen-base-test_20230914.120613_standard.xml) |

七份日志的 LLVM 配置命令均无显式 `LLVM_USE_SANITIZER` 或 `-fsanitize=`。Base-SC 的链接 flags 未带 D 中的 `--build-id=sha1`。三份较旧配置使用 `Unix Makefiles`，LLVM projects 不含 `lld` 和 `openmp`，目标列表含 RISCV。Base、Base-X 的 CMake 参数相同，构建根依赖仍有变化。后续如果使用 D 的 profile，BOLT 指令匹配情况需由实际构建的 stale 门禁验证。 [参数与 flag 原文](../../tools/bolt/results/task209/project-impact.json)

## 本地提交和差异

四个提交的作者和提交者均为 Hao Lin。发布提交及合并 READY 的上传提交沿用 Change-Id `I9d7f501f2482c0fb0048a86abd9ce6206b95fd47`，父提交均为 `d690b3a182db27ea100b574c5b31c352ffc90aef`。READY 与上传版的产品 tree 逐字节相同，tree 为 `b58acaab195ca09ad9c5b53a93cda99fc5e1a4f9`。发布版相对 204 发布提交只改 `packaging/llvm.spec`，其余门禁和 profile 资产字节不变。QB 子提交只在状态检查中允许 UNQUALIFIED。 [提交身份](../../tools/bolt/results/task209/commits.json) · [spec diff](../../tools/bolt/results/task209/selection.diff) · [READY diff](../../tools/bolt/results/task209/ready.diff) · [QB diff](../../tools/bolt/results/task209/qb.diff)

x86_64 默认开启 PGO。spec 在改写 bootstrap 工具链前读取 `_toolchain`。未定义选 D，`clang` 选 T，其他已定义值打印一行 `PGO_PROFILE_FALLBACK` 后使用批次 1。显式 `--define '_without_clang_pgo 1'` 关闭 PGO。选中项目后，缺行、重复、缺字段、损坏和生产版的 UNQUALIFIED 都会在 CMake 前退出。公开上传应使用合并 READY 的提交。 [上传说明](../../tools/bolt/results/task209/upload-message.txt) · [评审意见草稿](../../tools/bolt/results/task209/gerrit-comment-draft.txt)

## 验证

用 Tizen RPM 4.14.1 分别展开发布、QB 和合并 READY 上传版。每个版本覆盖三种工具链取值（未定义、`clang`、其他值 `gcc`）、三个架构和 24 组开关，共 216 组。每个版本 144 组 ARM 与批次 1 一致。总计 200 组基线展开包含 8 组带预期回退提示的 x86_64，另有 T 和 D 各 8 组走 PGO。显式关闭的构建脚本与批次 1 一致，只存在空行差异。三套 helper 参数检查均为 8/8。 [展开及 argv 检查](../../tools/bolt/results/task209/tests/validate_rpm.py) · [工具链选择回归](../../tools/bolt/results/task209/tests/test_toolchain_policy.py)

| 版本 | 展开 | 参数 | 原文 |
| --- | ---: | ---: | --- |
| 发布 | 216/216 | 8/8 | [矩阵](../../tools/bolt/results/task209/rpm-release/matrix.json) · [回退 diff](../../tools/bolt/results/task209/rpm-release/fallback-scriptlets.diff) · [argv](../../tools/bolt/results/task209/rpm-release/argv.json) |
| QB | 216/216 | 8/8 | [矩阵](../../tools/bolt/results/task209/rpm-qb/matrix.json) · [回退 diff](../../tools/bolt/results/task209/rpm-qb/fallback-scriptlets.diff) · [argv](../../tools/bolt/results/task209/rpm-qb/argv.json) |
| 合并 READY 上传版 | 216/216 | 8/8 | [矩阵](../../tools/bolt/results/task209/rpm-upload/matrix.json) · [回退 diff](../../tools/bolt/results/task209/rpm-upload/fallback-scriptlets.diff) · [argv](../../tools/bolt/results/task209/rpm-upload/argv.json) |

生产状态拒绝 UNQUALIFIED 4/4，QB 接受 UNQUALIFIED 4/4，生产接受 READY 4/4。四份 profile 的压缩和解压后大小、SHA256 均通过，四个 T/D 互换反例均被拒绝。对各版本的 packaging 文本全量扫描，非 ASCII 为 0。各版本的 14 份二进制资产单独登记大小与 SHA256。 [状态和资产结果](../../tools/bolt/results/task209/manifest-and-status.json) · [ASCII 扫描](../../tools/bolt/results/task209/packaging-ascii.json)

| 回归 | 结果 |
| --- | --- |
| PGO 选择及资产、Ninja 和运行时审计 | 30/30 PASS，17.526 s · [原文](../../tools/bolt/results/task209/test_pgo_review.repeat.txt) |
| 最终正确性反例 | 8/8 PASS，4.239 s · [原文](../../tools/bolt/results/task209/test_final_fixes.repeat.txt) |
| Clang 驱动 | 8/8 PASS，1.700 s · [原文](../../tools/bolt/results/task209/test_driver_gate.txt) |
| 驱动边界与取消 | 10/10 PASS，5.522 s · [原文](../../tools/bolt/results/task209/test_review_203.txt) |
| 运行时和构建参数边界 | 8/8 PASS，28.164 s · [原文](../../tools/bolt/results/task209/test_review_boundaries.txt) |
| 产品小型夹具 | 4/4 PASS，1.546 s · [原文](../../tools/bolt/results/task209/test_product_fixtures.txt) |
| 归档转换器重试 | 5/5 PASS，11.822 s · [原文](../../tools/bolt/results/task209/test_archive_retry_existing.txt) |
| OpenMP 与 Ninja 查询 | 3/3 PASS，237.915 s · [原文](../../tools/bolt/results/task209/test_gate_204.restored.txt) |
| 工具链选择及准备阶段失败 | 5/5 PASS，30.773 s · [原文](../../tools/bolt/results/task209/test_toolchain_policy.txt) |
| strip 布局夹具 | 9/9 PASS，0.003 s · [原文](../../tools/bolt/results/task209/test_strip_layout.txt) |
| 批次 1 helper 历史套件 | 393/393 PASS，112.003 s · [原文](../../tools/bolt/results/task209/legacy-full-repeat.txt) |
| SIGINT 时序用例单独复测 | 3/3 PASS，2.245 s · [原文](../../tools/bolt/results/task209/legacy-int-retest.txt) |

常规回归通过 483/483 项，另有 3 次 SIGINT 单独复测全部通过。重建的批次 1 套件首次前台运行有一个 SIGINT 用例在发信号前等不到心跳，当次 392/393。保留该次原文与复测。 [首次套件原文](../../tools/bolt/results/task209/legacy-full-first.txt)

驱动夹具使用保留的 Tizen Clang 22.1.8。运行时审计的 provider 夹具取自 Base-Dev 快照的 `compiler-rt-22.1.8-2.1.x86_64.rpm`。本次使用保留的 OpenMP 真实规则和独立 Ninja 夹具。204 的完整构建图已清理，完整图结果引用既有收据。发布版 helper SHA256 `1091d316ce0c750e08dfb87fd56e94ad8eeff3437afdb0ae775a1b1210416883` 与 204 发布版一致。 [204 完整图历史结果](../../tools/bolt/results/task204/archived-graph.txt)

## QB 分支与参数

| 项目 | 快照 | 附加变更 |
| --- | --- | --- |
| Tizen-Base-Toolchain | `tizen-base-toolchain_20261127.122133` | Gerrit 361324 |
| Tizen-Base-Dev | `tizen-base-dev_20261127.025007` | patchelf 364303，`3839c407bf2f72fe61d999508515838160235197` |

两组均使用 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` 的本次目标提交，等远端核对后才能触发。临时对照分支为 `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208`。
