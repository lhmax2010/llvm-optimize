# 244 以 Tizen 编译负载配比训练集

已统计两组 Unified 的 x86_64 编译负载。L6 性能以同源、与训练集不重叠的留出 TU 评估。

准备阶段上限 60 GB 和六小时。逐包锁定构建源码与预处理参数，保留 generated-header 来源，只运行必需的生成步骤。相对 L3b 超过 0.5% 的回退进入逐 TU 归因。

| 包 | 估算编译 CPU s | 比例 | 语言 | Clang |
| --- | ---: | ---: | --- | --- |
| chromium-efl | 296760.00 | 31.44% | C/C++ | clang |
| onnxruntime | 20704.00 | 2.19% | C/C++ | gcc |
| fluoride | 19056.00 | 2.02% | C/C++ | clang |
| grpc | 17360.00 | 1.84% | C/C++ | clang/gcc |
| coreclr | 15720.38 | 1.67% | C/C++ | clang |
| emulator-kernel | 15088.00 | 1.60% | C | clang |
| protobuf | 13432.00 | 1.42% | C/C++ | clang/gcc |
| openblas | 13374.16 | 1.42% | unknown | gcc |
| tensorflow2 | 12936.00 | 1.37% | C/C++ | clang |
| ceres-solver | 12408.71 | 1.31% | C++ | clang/gcc |
| openusd | 9464.00 | 1.00% | C++ | clang/gcc |
| openvino | 8400.00 | 0.89% | C/C++ | clang/gcc |
| spirv-tools | 6416.00 | 0.68% | C++ | clang/gcc |
| mic-bootstrap | 5756.24 | 0.61% | unknown | clang |
| nntrainer | 5439.29 | 0.58% | unknown | gcc |

覆盖 80% 的完整包清单位于机器可读结果。缺日志时采用记录中的估计方法，速度和覆盖率保留其估计属性。

语料准备停在 fluoride。Command '('env', 'GIT_TERMINAL_PROMPT=0', 'git', '-c', 'gc.auto=0', '-c', 'maintenance.auto=false', '-C', PosixPath('/home/linhao/Toolchain/development/llvm-optimize/archive/task245/local/e6-preparation/fluoride/source'), 'fetch', '--no-tags', '--depth=1', 'https://review.tizen.org/git/platform/upstream/fluoride', '81446d749965f8778bad4470e7dea9cd98484a18')' returned non-zero exit status 128.

[负载、语料、门禁及性能数据](../../tools/bolt/results/task244/)
