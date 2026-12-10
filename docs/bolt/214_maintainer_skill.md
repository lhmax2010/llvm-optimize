# 214 · 离线 profile 维护入口

**技能已整理为英文维护流程，已用 Native Server 风格的同一份配置验证 T 和 D。** 入口为 [SKILL.md](../../tools/skills/tizen-llvm-offline-profile/SKILL.md)，首次配置见 [new-host.md](../../tools/skills/tizen-llvm-offline-profile/references/new-host.md)，执行结果可按 [report-template.md](../../tools/skills/tizen-llvm-offline-profile/references/report-template.md) 回贴。[改动清单](#改动清单) 覆盖技能、指南、脚本、示例、训练资产和回归。单元测试 90/90 通过，技能结构校验通过，训练输入 SHA256 23/23 通过。未改产品仓库或包装内容，未触发 GBS 完整构建。

## 实测

在本机的隔离工作区模拟 Native Server 路径布局，读取上传提交 `19c064831d35f2a3b6efe99991a63bffb3df2116` 的稀疏检出。使用官方 T/D 快照真实的 repodata、build.conf 和 RPM 提取的训练 sysroot。共检查每份候选中 12 个包装文本文件和 14 个压缩资产。preflight 使用真实检查，dry-run 输出完整命令与八阶段计划。输出中的工作区和技能路径已替换为 `$WORKSPACE`、`$SKILL`。 [同一份 Native 配置](214/native-site.json) · [23 项 SHA256](214/training-SHA256SUMS.txt)

| 项目 | 快照 | MemAvailable B | 工作区可用 B | G1/G4 准入 | G6 准入 | 原始输出 |
| --- | --- | ---: | ---: | --- | --- | --- |
| T | `tizen-base-toolchain_20261127.122133` | 16,066,547,712 | 179,789,873,152 | 未准入 | 未准入 | [preflight](214/T-preflight.json) · [dry-run](214/T-dry-run.json) · [快照和 RPM 收据](214/T-snapshot.json) |
| D | `tizen-base-dev_20261127.025007` | 16,031,297,536 | 179,789,869,056 | 未准入 | 未准入 | [preflight](214/D-preflight.json) · [dry-run](214/D-dry-run.json) · [快照和 RPM 收据](214/D-snapshot.json) |

两组的配置、Git 身份、包装文本、build.conf、目标 C++ 头文件及语料校验均通过。当前资源低于完整构建准入线 336,578,967,135 B 和 10 GiB MemoryMax，G6 亦低于 16 GiB MemoryMax。计划仍覆盖八个阶段，每组 23 项训练。两个 dry-run 均报告 `executes_builds: false`。

新增一致性检查解析指南中每条工作流 CLI，检查仓库内链接，渲染两种 Native 配置并核对 tar 模式及 G5 参数。测试还覆盖完整语料校验、缺少或无效产品门禁收据、状态冲突、跨数据块的占位标记、私有调度夹具和保留原链接参数的重链接。单元测试耗时 0.975 秒。原有独立驱动的历史配置已迁为专用测试夹具。

## 维护行为

工作流以 x86_64 默认开启和初始 `_toolchain` 为准。两个项目独立生成成对资产。已选项目缺行时拒绝，其他已定义工具链回退。G4 和 G5 读取产品 Clang 驱动 Ninja 门禁收据。G5 适配器在原 GBS 根内重配、构建工具、重链并执行依赖核对。G8 的准入已与 G5/G7 对齐。新增主机准备工具从 GitHub 工作树复原 23 项语料，直接核对固定 SHA256，并按快照 repodata 准备配置和目标 sysroot。

新指南记录 QB 快照和 ARM 依赖、READY 合并上传及同 Change-Id 更新 patch set 的要求。首次真实运行仍需验证目标主机的 GBS 权限、保留构建根的可写性与完整门禁输出。本次证据覆盖 preflight、dry-run 和夹具。

## 改动清单

- `docs/workflow/llvm-pgo-bolt-refresh.md`
- `tools/skills/tizen-llvm-offline-profile/SKILL.md`
- `tools/skills/tizen-llvm-offline-profile/assets/training/aarch64/llvm_sema_SemaExprCXX.ii.xz`
- `tools/skills/tizen-llvm-offline-profile/assets/training/armv7l/llvm_sema_SemaExprCXX.ii.xz`
- `tools/skills/tizen-llvm-offline-profile/config.example.json`
- `tools/skills/tizen-llvm-offline-profile/references/common-failures.md`
- `tools/skills/tizen-llvm-offline-profile/references/compiler-launch.md`
- `tools/skills/tizen-llvm-offline-profile/references/gates.md`
- `tools/skills/tizen-llvm-offline-profile/references/manifest-schema.md`
- `tools/skills/tizen-llvm-offline-profile/references/new-host.md`
- `tools/skills/tizen-llvm-offline-profile/references/per-project.md`
- `tools/skills/tizen-llvm-offline-profile/references/pgo-match-method.md`
- `tools/skills/tizen-llvm-offline-profile/references/qualification.md`
- `tools/skills/tizen-llvm-offline-profile/references/report-template.md`
- `tools/skills/tizen-llvm-offline-profile/references/resource-budget.md`
- `tools/skills/tizen-llvm-offline-profile/references/training-set.md`
- `tools/skills/tizen-llvm-offline-profile/refresh.example.json`
- `tools/skills/tizen-llvm-offline-profile/scripts/g5_native.py`
- `tools/skills/tizen-llvm-offline-profile/scripts/manifest.py`
- `tools/skills/tizen-llvm-offline-profile/scripts/pgo_pair.py`
- `tools/skills/tizen-llvm-offline-profile/scripts/prepare_host.py`
- `tools/skills/tizen-llvm-offline-profile/scripts/refresh.py`
- `tools/skills/tizen-llvm-offline-profile/tests/fixtures/legacy-pipeline.json`
- `tools/skills/tizen-llvm-offline-profile/tests/test_maintainer_docs.py`
- `tools/skills/tizen-llvm-offline-profile/tests/test_pgo_pair.py`
- `tools/skills/tizen-llvm-offline-profile/tests/test_refresh.py`

报告附件位于 [docs/bolt/214](214/)。
