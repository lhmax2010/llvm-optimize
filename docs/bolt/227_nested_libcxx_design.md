# 嵌套 libc++ Ninja 图的 PGO 门禁设计

启用 compiler-rt 的嵌套 libc++ 或 libc++abi 时，启用变更应同时把运行时编译门禁接入每个实际生成的子图。LLVM 22.1.8 两组 PS2 QB 均未配置这些子图，因此可用作现有范围的回归对照。覆盖验证需要能够生成三类子图的配置。 [224 设计草案](224_commitments_plan.md) · [PS2 子图证据](223_hq_review2.md)

## 插入点与预期子图

在 `compiler-rt/cmake/Modules/AddCompilerRT.cmake` 的 `add_custom_libcxx` 中，为 `ExternalProject_Add` 注册一个步骤。依赖关系为 **configure → PGO 子图审核 → build**，让每次生效的子图配置都先通过检查。若存在能直接进入子项目编译或安装的其他路径，令这些目标同样依赖审核。特别检查源码中通过 `cmake --build ... --target install` 调用的 CMake 3.26 兼容安装步骤。记录失败的目标和阶段。 [ExternalProject 和安装步骤](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/cmake/Modules/AddCompilerRT.cmake#703)

在调用 `add_custom_libcxx` 时登记 PGO 状态、target 名、arch、配置根和预期生成器及文件，按 target 与 arch 去重。由 CMake 实际启用的 `libcxx_tsan_*`、`libcxx_msan_*`、`libcxx_fuzzer_*` 目标生成登记。对未启用的目标保存配置和条件。主流程可把登记数量与通过的子图数量一并汇总，确保 Web/QB 日志可追查。单纯扫描磁盘无法判断本应生成的图是否缺失。成功证明绑定子图及其 rules、include 图和审计所读响应文件的摘要。CMake 重新配置后使旧证明作废，避免 Ninja 隐式重生成绕过此步骤。

## 驱动探针和失败语义

在登记的子构建工作目录查询 Ninja 命令和目标，并复用现有 helper 的编译边枚举和 Clang `-###` 驱动解析。对编译和链接按 runtime-only 规则判断有效参数，包含 response file 和重复出现的选项。子图中的编译器可能是 bootstrap 或刚生成的 Clang，探针使用该边本身的实际编译器和环境。覆盖单文件、多架构和非默认构建目标。 [PS2 探针和主图入口](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/packaging/clang-bolt-helper.py#845)

配置后找不到预期 build.ninja、图路径越过生成根、未能枚举可构建的运行时边、命令无法安全解析、驱动非零退出、出现有效 profile-use 或超过明确的超时预算，均停止对应项目。记录项目、族、arch、图路径、已检查的边数、运行时间和首错。若未启用 PGO，现有基线路径不新增审核依赖。启用了 PGO 但未启用任何子图时，配置日志与登记应能解释零子图。主图检查和发行包运行时审计继续覆盖各自范围。

## 真正创建子图的 Linux 验证

使用 Linux x86_64 项目的 Clang 原生构建，将同一个 LLVM 源码树中的 libc++ 与 libc++abi 目录显式交给 compiler-rt。在基于项目列表的配置中核对 `LLVM_EXTERNAL_LIBCXX_SOURCE_DIR` 和 `LLVM_EXTERNAL_LIBCXXABI_SOURCE_DIR`。启用 compiler-rt 的 sanitizer、libFuzzer 和 tests，复用具备 sanitizer 运行条件的 x86_64 架构。对 TSan 核对启用的平台、Clang 和受支持架构条件。对 MSan 确认进入 tests 子目录。对 Fuzzer 确认 Linux 条件和源路径。 [源码路径选择](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/CMakeLists.txt#802) · [TSan 条件](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/tsan/CMakeLists.txt#21) · [MSan 测试子图](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/msan/tests/CMakeLists.txt#132) · [Fuzzer 条件](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/fuzzer/CMakeLists.txt#138)

供未来启用变更使用的验证参数如下。实测时在对应的 PGO 配方上叠加这些选项，并保证 `COMPILER_RT_CAN_EXECUTE_TESTS` 的配置结果为真。

```text
-DLLVM_ENABLE_PROJECTS=clang;compiler-rt
-DLLVM_TARGETS_TO_BUILD=X86
-DLLVM_INCLUDE_TESTS=ON
-DCOMPILER_RT_INCLUDE_TESTS=ON
-DCOMPILER_RT_BUILD_SANITIZERS=ON
-DCOMPILER_RT_BUILD_LIBFUZZER=ON
-DCOMPILER_RT_USE_LIBCXX=ON
-DLLVM_EXTERNAL_LIBCXX_SOURCE_DIR=<source>/libcxx
-DLLVM_EXTERNAL_LIBCXXABI_SOURCE_DIR=<source>/libcxxabi
-DCOMPILER_RT_TEST_COMPILER=<native-clang>
```

先构建三个 ExternalProject 的实际目标，保存 configure 日志、各自 `build.ninja` 的摘要和带正数量的探针结果。验收至少有一个受支持 arch 的 `libcxx_tsan_*`、`libcxx_msan_*`、`libcxx_fuzzer_*` 均被 configure 和 build。CMake 配置可用同一 Linux 构建尝试。若某族与另一个配置条件冲突，可以分别生成和测量，须每一族都有实际图和真实命令。然后复验 Toolchain/T 与 Base-Dev/D 打包路径和首次正式使用启用变更的配置。

| 用例 | 注入或操作 | 预期 |
| --- | --- | --- |
| 干净图 | 三个实际子图各包含普通编译和链接 | 所有子图在 build 前通过 |
| TSan 编译 | 向一个真实 C++ edge 注入有效 `-fprofile-instr-use` | 当前子图拒绝，编译未开始 |
| MSan 边 | 向真实测试 libc++ 子图编译注入同一参数 | 进入 tests 的配置独立拒绝 |
| Fuzzer 链接 | 注入链接器驱动能识别的 profile-use，含一例 response file | Fuzzer 子图拒绝，安装和部分链接未开始 |
| 缺图与路径 | configure 返回成功后移除预期图，或用解析出界的路径 | 失败并打印预期目标与路径 |
| 完整性 | 非默认目标注入，或驱动异常、不可解析命令、探针超时 | 拒绝并指出首错 |
| CMake 重配 | 先验证干净图，再变更 flags 并重新配置 | 审核重跑，坏配置失败 |
| 关闭 PGO | 使用相同的模块启用配置并关闭 PGO | 基线路径可构建 |
| 当前发布配置 | 复验两组未启用 libc++ 子图的包配置 | 零预期子图，主图和最终产物仍通过 |

## 核对发布的 libFuzzer

在 Linux Fuzzer 实构建中保存 `partially_link_libcxx` 构建记录，核对三个发布 runtime 的 `-r` 命令实际读取已通过检查的 `libcxx_fuzzer_*/lib/libc++.a`。记录已审计子图、安装后的 libc++.a、部分链接对象及最终归档的身份。用 `llvm-ar t` 核对 `fuzzer`、`fuzzer_no_main` 和 `fuzzer_interceptors` 归档成员，用 llvm-nm/readelf 核对成员符号、重定位和依赖，复查部分链接后有没有新增 IR PGO 标记或 profile runtime 依赖。最终校验针对待发布的 RPM，能覆盖中间产物被替换或归档组装错误。 [部分链接命令和三个归档](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2/compiler-rt/lib/fuzzer/CMakeLists.txt#138)

启用 libc++ 模块的同一变更交付上述插入点、登记、审核、负例、实构建与发行包证据。当前文档定稿，产品实现和打包验证随启用变更提交。
