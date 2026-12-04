# 193 · Base-Dev 成对 profile 夜间接续

<!-- summary -->
**仅 T 行的回退已通过验证并快进推送。** 候选 head `df59b817e0fccc98cecfd6f630070d02240b61a2`，分支 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`。明天 Toolchain QB 用 `tizen-base-toolchain_20261127.122133` 并加入 Gerrit 361324（keyutils）。Base-Dev QB 用 `tizen-base-dev_20261127.025007`。 此时 Base-Dev 按批次 1 构建。
<!-- /summary -->

## 身份核对

工作区原先从全局 Git 配置继承 `liushanshan <ss0217.liu@samsung.com>`，Git 身份环境变量均未设置。已只在证据仓库及本任务的独立 llvm 仓库配置 `Hao Lin <hao.lin@samsung.com>`。原 llvm 候选仓库本身已有相同本地身份。`c30757b9..c2dadeba` 的 19 个批次 2 提交，作者和提交者均为 Hao Lin。MLGO 基线的作者属于上游变更，既有历史保留。 [配置来源与 bolt-v4 原 head 作者](../../tools/bolt/results/task193/identity-audit.json) · [逐提交作者](../../tools/bolt/results/task193/candidate-authors.tsv)

## G4-D 的首错

~~~text
[    0s] /usr/bin/build: line 1215: cd: /home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/gbs-root/local/sources/tizen_base_toolchain_standard/llvm-22.1.8-1: No such file or directory
[    0s] llvm.spec is empty.  This should not happen...
~~~

GBS 2.1.1 已取得 repo 元数据并解析依赖。tar 模式随后试图进入 `local/sources/tizen_base_toolchain_standard/llvm-22.1.8-1`，但 190 未填充该目录。失败发生于构建根初始化之前。服务日志的 CalledProcessError 包装了这个返回值。 [首错上下文](../../tools/bolt/results/task193/G4-first-error.txt)

| 项 | 190 G4-D | T 的 G4（160） | V-T（187） |
|---|---|---|---|
| gbs.conf | Base-Dev 20261127.025007，D build.conf | Toolchain 历史快照和对应配置 | Toolchain 20261127.122133，T build.conf |
| 源提交 | `36986ea8` | `0ef611d9` | `c2dadeba` |
| 入口 | 直接 build，tar 模式，缺预置源码 | 先 export，布置 profile、spec、tar 再使用 tar 模式 | 先单独 native export，布置完整源码再使用 tar 模式 |
| 构建根 | GBS 自管私有 G4 根 | gbs-driver 与预备私有根 | gbs-driver 与预备私有根 |
| `--define` | jobs、两个 SMP 参数及 mlgo 为 2，PGO 开、BOLT 关，配方内 wrapper | 同组并发参数为 6，PGO 开、BOLT 关，`_buildshell` | 同组并发参数为 4，PGO/BOLT 开，`_buildshell` |
| build 的 upstream 与导出选项 | `--upstream-branch task190-generation-export --upstream-tag upstream/22.1.8 --no-patch-export` | build 无显式 upstream 参数和 no-patch-export | build 无显式 upstream 参数，带 `--no-patch-export` |

本次先做 native export，并填充 GBS profile 期望的目录。预检用一次性 spec 在实际编译开始前输出标记并退出。正式 G4 恢复 `36986ea8` 的原始 spec，沿用同一份 52,530,384 B profdata 和原门禁。只通过 `gbs build` 使用已有的 GBS 权限。 [三个完整 argv 和配置](../../tools/bolt/results/task193/gbs-command-comparison.json) · [190 G3 收据](../../tools/bolt/results/task190/G3-D-profdata.json)

完整构建按 336,578,967,135 B 的磁盘线准入，磁盘看门狗为 42,949,672,960 B。内存按用户给定公式和并发档位准入，G6-D 至少 16 GiB。D 失败或 2026-12-04 04:00 PST 仍未完成时启用回退，运行中的 D 继续完成并追加 D 行。
首次预检导出完成，预期比对遗漏了 GBS 在 spec 中追加的 `VCS: #<提交>`。已确认它是唯一的导出文本差异，修正比对后复用同一次 native 导出继续初始化。 [首次预检记录](../../tools/bolt/results/task193/G4-preflight-first.json)

回退候选 `df59b817e0fccc98cecfd6f630070d02240b61a2` 在本地通过三架构展开、8/8 argv、helper 393/393、ASCII 和对外文本扫描。它保留 187 回退的 helper 和 spec，并把历史 T 清单元数据中的本机路径换成可移植标识。T 的 profile 条目、大小和 SHA256 经核对相同。缺 D 项目映射时，两种 BOLT 开关组合均按基线通过。有 T 行但资产损坏的夹具仍以非零退出。独立计时器 `llvm-opt-task193-deadline.timer` 的下次触发为 2026-12-04 04:00 PST。 [回退收据](../../tools/bolt/results/task193/fallback-prepared.json) · [语义夹具](../../tools/bolt/results/task193/fallback-static/fallback-cases.json)

追加 D 行的两条路径（从初始候选或从回退继续）均通过本地合成静态夹具。原配方展开也核对了 D profile 选择、运行库排除和 BOLT 关闭。 [追加路径夹具](../../tools/bolt/results/task193/integration-path-fixture.json) · [G4 展开](../../tools/bolt/results/task193/G4-expanded-preflight.json)

预检已通过实测。GBS 成功走到 `%prep` 和 `%build` 的预检标记，随后按设计退出 86，没有进入编译。GBS 将日志移到本地仓库的 fail 归档，初版校验只查临时 `.build.log`，因此把这次完成误判为失败。已从归档核实标记、源目录以及恢复后的原 spec，复用已初始化的根进入正式 G4。 [预检标记](../../tools/bolt/results/task193/G4-preflight-sentinel.txt) · [旧校验记录](../../tools/bolt/results/task193/G4-preflight-log-check.json)

正式 G4 完成 CMake 配置，记录的编译、ThinLTO 和链接并行度为 4/4/1。旧预检日志按原 SHA256 留存，包构建收据以 GBS 的成功归档为准。 [日志归档记录](../../tools/bolt/results/task193/G4-log-selection.json)

G4-D 的 PGO Ninja 门禁通过，扫描 25,940 条边，违规为 0。Ninja 已开始编译。G5 的输入图与调度脚本存在，23 项训练输入 SHA256 重新核对通过。 [门禁原文](../../tools/bolt/results/task193/G4-D-ninja-gate.json)

<!-- dynamic -->
## 阶段与资源

| 阶段 | 状态 | 时间（PST） | MemoryMax（B） | 耗时（秒） |
|---|---|---|---:|---:|
| G4-preflight | PASS | 2026-12-03T06:48:40-08:00 | 15614795776 | 467.464 |
| G4-D | PASS | 2026-12-03T08:03:25-08:00 | 16572624896 | 4474.481 |
| G5-D | STOP | 2026-12-03T08:05:53-08:00 | 16594522112 | 137.376 |
| fallback | RUNNING | 2026-12-04T04:00:00-08:00 | — | — |

G5-D 首错。

~~~text
RuntimeError: unexpected runtime dependency: 	/lib64/ld-linux-x86-64.so.2 => /home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/usr/lib64/ld-linux-x86-64.so.2 (0x000073e7d3512000)
~~~

[GBS 导出和初始化收据](../../tools/bolt/results/task193/G4-preflight-proof.json)

[G4-D 完整命令](../../tools/bolt/results/task193/G4-command.json)

[G4-D 门禁与 RPM](../../tools/bolt/results/task193/G4-D-packages.json)

[回退候选远端核对](../../tools/bolt/results/task193/fallback-push.json)
