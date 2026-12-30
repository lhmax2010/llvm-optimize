# LLVM 训练与 BOLT 候选评估

**建议 1 月优先验证 L6，保留 E 作为回退方案。** 两者都用 `-icf=safe`。L6 的工作量加权训练在同一时段配对中使 Tizen177 的 CPU 时间比 E 低 3.46%，Chromium 单核高 0.27%。clang 大 13704 字节。Tizen 的收益值得继续验证，Chromium 仍慢于 G。比值与区间来自下文两份配对 summary，大小来自 L6-compiler.json 和 E-compiler.json。

L6 通过本地构建门禁。**正式计时受 governor 限制，补充实测只用于排定候选顺序。** 当前发布仍用 Batch 2。产品决策前由用户在没有其他项目计时的窗口设置 `sudo cpupower frequency-set -g performance`，用相同的基准重新配对。结束后用 `sudo cpupower frequency-set -g powersave` 恢复。还需按[冻结清单](247_workflow_freeze.md)完成 Native Server T/D 刷新、QB 与整包对比。

## 跨轮次的实测记录

比值是各 TU 配对 CPU 时间比的多轮中位数再取几何平均，越低越快。分母分别为 G 和 L0。各行使用原实验的对照，不按不同轮次的点估计排序。以下路径相对 `tools/bolt/results/`。原始记录与 SHA-256 见 [historical.json](../../tools/bolt/results/task247/historical.json)。

| 候选 | Chromium 单核 / G | Tizen177 / L0 | clang 字节 | ICF | 已有门禁 | 数值来源 |
|---|---:|---:|---:|---|---|---|
| L0 | 1.08407 | 1.00000 | 221382048 | 未指定 | stale、strip、RW 通过 | H、P |
| L3 | 1.04231 | 1.01435 | 223987376 | 未指定 | stale、strip、RW 通过 | H、P |
| L3b | 1.02522 | 0.97563 | 129980760 | 1 | 缺 GNU_STACK，排除 | H、U |
| L4 | 1.04154 | 0.99325 | 221167496 | 未指定 | stale、strip 通过 | H、P |
| L4b | 1.03389 | 0.97311 | 127907344 | 1 | use-gnu-stack，排除 | H、U |
| L5 | 1.04115 | 0.99277 | 223970728 | 未指定 | stale、strip 通过 | H、P |
| L5b | 1.03267 | 0.97498 | 129992248 | 1 | use-gnu-stack，排除 | H、U |
| B | 1.03405 | 0.99716 | 129981656 | 1 | 消融检查通过 | BE、A |
| D | 1.03405¹ | 0.99716¹ | 129981656 | 1 | 消融检查通过 | BE、A、D |
| E | 1.03678 | 1.00069 | 129981688 | safe | 消融检查通过 | BE、A |
| L6 | 1.04394 | 0.96244 | 129995392 | safe | 本地门禁通过，计时仅诊断 | 下表两份 summary、task247/task244/L6-compiler.json |

¹ B、D 两份 clang 的 SHA-256 完全相同。表内 D 对 G、L0 的数字引用 B 标签下该二进制的实测值，只计一次。D 标签的 Chromium 独立测试只对 L3，D/L3 为 0.99063，未与其他轮次相乘。B 行选用与 E 同轮的记录。

- H 来自 `task241/benchmark-scores.json` 的 variants。P 取 `task240/{L0,L3}-compiler.json` 和 `task241/{L4,L5}-compiler.json`。U 取 `task241/{L3b,L4b,L5b}-{rewrite,phdr}.json`。保留的 L0、L3、L3b 编译器又用 readelf 核对栈，见 historical.json 的 observed_GNU_STACK。历史栏只列证实的检查，缺少的门禁未追认。
- BE 来自 `task243/chromium-G-L3-B-E/summary.json`、`task243/tizen177-L0-L3-B-E/summary.json`。A 取 `task243/{B,D,E}-{compiler,rewrite,stack,phdr,objects}.json`。消融检查包括 stale、strip、原件和两种加速改写后的 RW 栈、两种 PHDR 与对象对照。D 单列测试见 `task243/chromium-L3-A-D/summary.json`。
- B 的 ICF 折叠 39069 个函数，E 折叠 37414 个，E 多 32 字节。E/B 的 Chromium 比值为 1.00230，95% 区间为 [1.00143, 1.00303]。Tizen177 为 1.00318，区间为 [1.00151, 1.00481]。B 有微小优势，两个区间均落在原定 ±1% 内。选 safe 可减少对潜在地址敏感函数的折叠，代价在这组数据上可量化。详见 `task243/be-selection.json`。C 的 `task243/C-stack.json` 未找到 GNU_STACK。所有带 `-use-gnu-stack` 的组合一律排除，即便 PHDR 通过。

## L6 训练输入

245 留下了 `task244/workload.json`、`package-selection.json`、worker 日志和 fluoride 的固定提交，未留下可直接训练的新增预处理文件。本次在独立目录补齐源码、RPM 和编译图。下列新增证据均位于 `task247/task244/`。根据各包 worker 记录逐个匹配 RPM，核对仓库元数据、大小和 SHA-256。每包原始提交、训练与留出源码、参数和 RPM 明细均在 `<包名>-corpus.json`。没有向 Gerrit 写入。

| 包 | 固定版本 | 编译图候选路径 | 新增训练 | 独立留出 | 方法 |
|---|---|---:|---:|---:|---|
| fluoride | 81446d749965 | 875 | 8 | 10 | 重放 GN 及 Ninja compdb。worker 的 GN 声明 gcc/g++，实验用 Clang 预处理和训练 |
| grpc | d9ec9f6b65fd | 1051 | 8 | 10 | 套用 spec 中的两个补丁，关闭 CMake 下载 |
| coreclr | e47fb9089139 | 1220 | 7 | 10 | 重放原生 CoreCLR 配置，使用源树自带版本文件及 cDAC stub，未构建托管生成工具 |
| emulator-kernel | 1b256db3be19 | 437 | 7 | 10 | LLVM=1、tizen_emul_defconfig、prepare，取 kernel、mm、fs、lib 的 Kbuild 命令。预处理后禁用 unused-value 诊断 |

按 245 的大小排名分散取样，排除汇编和无法用固定 Clang 编译的预处理文件，再分配训练与留出位置。筛选明细见 `task247/logs/screen/*.jsonl`。这些是工作量代理样本，无法代表四个完整的包构建。原 23 个 D 和 15 个 Chromium 输入沿用 `task240/training-plan.json` 的顺序与摘要。新增 30 个训练和 40 个留出，合计 108 个输入的摘要各不相同。新增部分另查源文件内容无交集。见 `input-verification.json`、`L6-training-plan.json`、`heldout-inputs.json`。

## 构建和门禁

L6 在本机按 D 工程做了完整的插桩、合并、PGO 构建、BOLT 插桩与重写。复核文件在 `task247/task244/`，压缩的原始命令日志在 `task247/logs/build/`。

| 检查 | 实测结果 | 证据文件 |
|---|---|---|
| G1 插桩 | 5357 条代码生成边与产品参考一致，静态计数器告警为空 | G1.json、G1-G4-flags.json |
| G2/G3、G6 | PGO 与 BOLT 各 68 个训练记录，顺序和输入摘要相同。smoke 未合并 | G2-G3.json、G6.json、L6-checks.json |
| Ninja PGO | 两次分别有 5357 和 5463 条 profile-use 编译边，均有 874 条运行时编译边，违规均为 0 | L6-ninja.json |
| BOLT | 与 E 的参数逐项一致。N=23376，S=0，U=1，R=0.004278%，S/N=0%，均低于 5%。safe 折叠 37156 个函数 | L6-compiler.json、L6-rewrite.json、L6-bolt.log |
| strip | 加载布局等价检查通过 | L6-rewrite.json 的 strip.preserved |
| runtime | 用产品 helper 核对本地产物清单，1 个可执行文件、2 个共享库、2 个归档共 192 个成员，发现 0 项。clang 的 NEEDED 集合与 L3 相同 | L6-runtime.json、L6-compiler.json、runner/train_e6.py |
| PT_GNU_STACK、PHDR | 原件及两种 patchelf 改写均有唯一 RW 栈。legacy、fixed 两条路径的 PHDR 均通过 | L6-stack.json、L6-phdr.json |

本地 runtime 审计覆盖 clang、libLLVM、libomp、builtins 和 profile 归档。产品 RPM 的完整安装清单、T 工程和 QB 仍需单独验收。两套 profile 保留在本机，提交的 `E3-final-manifest.json` 是 245 驱动沿用的文件名，内容由本次 L6 生成。

## 同时段配对

严格的 245 计时准入未通过。见 `task247/task244/{chromium-G-E-L6,tizen177-L0-E-L6}-strict/calibration/`。本机 intel_pstate 的 governor 是 powersave，用户级 performance 电源配置只把 energy_performance_preference 切到 performance。没有使用 sudo 或改写系统 governor。下表仅作诊断，不能替代 performance governor 下的正式复测。

其余沿用 245 的脚本。Chromium 的 40 个 TU 固定 CPU 1，Tizen 的 177 个 TU 固定 CPU 1–7。每组先预热一轮，分别保留 5、10 轮，每轮轮换顺序。L0 的 30 个校准输入重复两次，要求目标文件相同，CPU 差异不超过 3%，墙钟不超过 5%。轮次前后各核忙占比至多 10%，检查 glibc 干扰和电源策略稳定性。噪声超限整轮作废并延迟 15 分钟重试。区间沿用 task240 的按 TU 重采样方法。逐轮证据在 `task247/task244/epp-diagnostic/`，校准中的 controlled 仅对本次诊断电源条件生效。

| 工作负载 | E / 基线 | L6 / 基线 | L6 / E | L6 / E 的 95% 区间 | 来源目录中的 summary.json |
|---|---:|---:|---:|---:|---|
| Chromium 单核，G | 1.04127 | 1.04394 | 1.00268 | [1.00100, 1.00437] | [chromium-G-E-L6](../../tools/bolt/results/task247/task244/epp-diagnostic/chromium-G-E-L6/summary.json) |
| Tizen177，L0 | 0.99907 | 0.96244 | 0.96544 | [0.96250, 0.96822] | [tizen177-L0-E-L6](../../tools/bolt/results/task247/task244/epp-diagnostic/tizen177-L0-E-L6/summary.json) |

两列基线比和直接配对比分别由原始 TU 数据计算。中位数运算后不保证可以相除还原。两组的 powerprofilesctl 临时请求退出时均自动释放。

## 资源和复核

见 [admissions.jsonl](../../tools/bolt/results/task247/admissions.jsonl) 和 [runs.jsonl](../../tools/bolt/results/task247/runs.jsonl)。构建、BOLT 和计时均先确认 246l 为 done 且一分钟负载低于 2。语料准备单独记录。依据 task240/resources.jsonl 的实测峰值留出 15% 和额外 4 GiB，单元限制 20 GiB 以内，禁止使用交换空间。G1 和 G4 采用 -j6，链接并发为 1。原始数据目录和运行脚本见 [runner](../../tools/bolt/results/task247/runner/README.md)。

## 245 诊断队列

原 `llvm-opt-task245-run-diag-ablation-tizen177-1798544183` 已标为 **INTERRUPTED**。在上一轮启动期间，用户管理器于 12 月 29 日 03:36:28 启动单元，03:37:42 在停止 default.target 的同时停止该单元。旧日志仅有校准成功，缺少轮次和 summary。当前 systemctl 查不到该临时单元。依据为 [status 与 journal](../../tools/bolt/results/task247/logs/readunit.log)、[旧日志](../../tools/bolt/results/task247/logs/diag245.log) 和 [原记录](../../tools/bolt/results/task245/state.json)。

以原参数 `timing.py --defer-on-noise 243 tizen177 L3 A D` 重跑，[严格准入](../../tools/bolt/results/task247/logs/diag-original.log)因 governor 返回 75。另用与本轮 E/L6 相同的电源策略完成独立诊断。CPU 1–7，预热后 10 轮，A/L3 为 0.99945，D/L3 为 0.99868，D/A 为 1.00007，三个 95% 区间都包含 1。详见[诊断汇总](../../tools/bolt/results/task247/task243/epp-diagnostic/tizen177-L3-A-D/summary.json)。不把诊断结果记作旧单元成功。

## Chromium 全量构建

**G 的构建有效，COMPILE_O 恰为 40977 步，三个要求的链接产物齐全。** 本次完成一次 G 全量构建，没有成对的候选整包计时，不能据此推断 L6 的整包加速。245 旧的四对象结果仍为 INVALID。

从本机对象库检出 `d51652eb47a2e10766135ae5bc6e4e3df2304a34`，使用全新工作树和空 out 目录。GN 后检查无历史 .ninja_log。按 QB 的目标集合、symbol_level=0、-j6 运行，Ninja 成功退出。构建图预检数为 40775，验收数取实际 .ninja_log 的 COMPILE_O，允许区间为 40158–41796。详见[启动参数和图](../../tools/bolt/results/task247/task245/epp-diagnostic/full-clean247-G-graph.json)、[原始 Ninja 记录](../../tools/bolt/results/task247/task245/epp-diagnostic/full-clean247-G-ninja_log.gz)和[分类明细](../../tools/bolt/results/task247/task245/epp-diagnostic/full-clean247-G-ninja-timing.txt)。

| 链接产物 | 字节 | 链接用时，毫秒 |
|---|---:|---:|
| libchromium-impl.so | 521027648 | 413800 |
| libchromium-ewk.so | 267944 | 511 |
| chrome_tizen | 10688 | 196 |

各文件都有实际链接记录。本地保留三个文件，逐一复核 ELF 类型、字节数和 SHA-256。单独移除验证目录中任一产物的引用都会触发 REQUIRED_LINK_MISSING。见[构建及产物清单](../../tools/bolt/results/task247/task245/epp-diagnostic/full-clean247-G.json)与[独立复核](../../tools/bolt/results/task247/task245/epp-diagnostic/full-clean247-G-independent-check.json)。

同一清单记录 GN/预检和 Ninja 合计 13040.15 秒，Ninja 为 12966.18 秒。和 TU 诊断一样，governor 为 powersave，计时标记 controlled=false。用户级 performance 请求已释放。此次全量构建的 [systemd 日志](../../tools/bolt/results/task247/logs/full-1798647398.log)记录峰值 20.0 GiB、单元交换空间峰值 0。后续同规模构建按此次实测值需要至少 27 GiB 可用内存，当前 245 单元上限只有 20 GiB，未继续启动下一份整包。恢复整包对照前需先解决内存准入和 governor 条件。
