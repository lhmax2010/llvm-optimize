# GCC 14.2 真实构建 ABI 与测试

## 结论

已完成树的导出名、符号版本、绑定及版本定义与 R 相同。直接 ABI 基线比较通过，子集相对 R 无新增 FAIL。已有 FAIL 仍计入表中，未作为通过处理。

## 构建范围

在 x86_64 本机从已核对的源码提交分别配置、编译 GCC 和目标 libstdc++。R 为 49c5060508c，后两层使用从导出邮件应用得到的树。构建前可用空间为 246.9 GiB。各树配置参数、源码提交及动态符号清单在 h- 文件中。编译期间最多四个任务，使用低优先级和空闲 I/O，配方开始前检查可用内存。

原生目标、宿主和构建三元组均采用 x86_64-tizen-linux-gnu。以 packaging/gcc.spec 的本机选项为基础，选择 C、C++，关闭 bootstrap 与 multilib，将 prefix 放在本地构建目录。使用打包的 GMP、MPFR、MPC 和 ISL。宿主为 Ubuntu，使用宿主 glibc、zlib 与多架构头文件目录。缺少实际 RPM_OPT_FLAGS，取 -O2、spec 的 fortify 与 sanitizer 设置。使用私有目录解包的 m4、flex、bison 和 ccache。make 目标为 all-gcc 与 all-target-libstdc++-v3，跳过文档生成。未安装系统软件包。首次尝试的环境变量 U 与 libiberty 的构建变量重名，取消导出并从干净目录重新配置。R 的首次直接执行遗漏了部分 xfail 标注和 21 个沿用源码，改用完整的 E3 输入集合、统一负例规则后全量重跑，以重跑为准。

## 验证

| 树 | 导出名 | 增 / 删 | 版本化符号增 / 删 | 版本节点增 / 删 | check-abi 命令退出码 | 直接基线比较退出码 | PASS | FAIL | MISSING | 新增 FAIL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R | 6059 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 | 773 | 124 | 5 | 0 |
| L1F | 6059 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 | 819 | 78 | 5 | 0 |
| L2F | 6059 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 | 825 | 72 | 5 | 0 |

readelf 对每棵树直接读取 libstdc++.so 的已定义可见 GLOBAL、WEAK、UNIQUE 符号，分别核对去版本名称、含 @ 或 @@ 的名称、类型、绑定、可见性、版本定义及父节点。完整差异见 h-comparison.json。对照使用实际构建的 R。发行版 ABI 历史基线另行比较。

runtest 为 MISSING。已调用 make check-abi，规则允许忽略缺失的 runtest，所以单独记录命令状态。另按 abi.exp 的方法运行 extract_symvers 并编译 testsuite_abi_check 对照本树 x86_64 基线。DejaGnu 的完整 check-target-libstdc++-v3 和正式 .sum 比较为 UNVERIFIED。

直接执行采用一致的第一层 E3 子集源码及第二层 E3 的 24_iterators、25_algorithms 和 std/ranges 附加路径、各树实际的 xg++、生成头和动态库。运行前用 ldd 确认探针加载新库。按测试路径对比，h-new-failures.tsv 逐项列出新增 FAIL。R 缺少较新的范围接口，基线 FAIL 不作为新增失败。各树本地仅保留 libstdc++.so、配置和日志、测试结果。完整多架构 Base / Unified QB 含 llvm 仍为 UNVERIFIED。
