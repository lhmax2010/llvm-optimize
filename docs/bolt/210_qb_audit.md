# 210 · QuickBuild 实测提交与重跑参数

**1253246 和 1253248 均为 Tizen-Base-Dev，三架构通过。** 1253246 实测 `ada9d62ef21896ec5cd5516a43ffb7a0912c0180`，覆盖旧项目宏的 D 组 PGO+BOLT。1253248 实测 `5ad2a9f7b61f5471d19090751fe764d7b1b513a9`，走无宏回退和批次 1 BOLT。两个编号均未覆盖 209 的 `_toolchain` 自动识别，需在 Toolchain 和 Base-Dev 重跑。候选分支已更新到 `02700c69a19afcd5b3ae0fb3a3fb3d75318f9f8a`，临时发布分支已删除，远端已核对。 [1253246](https://quickbuild.tizen.org/build/1253246/overview) · [1253248](https://quickbuild.tizen.org/build/1253248/overview) · [远端核对](../../tools/bolt/results/task210/remote-after.tsv)

## 构建身份和三架构结果

两组的输入快照都是 `tizen-base-dev_20261127.025007`，触发输入均加入 patchelf 364303（`3839c407bf2f72fe61d999508515838160235197`），均未加入 361324。触发页记录提交 SHA，分支根据推送前的远端头对应。触发控制日志第 1640、2488 行均含对应 LLVM 与 patchelf 提交。子构建 1253264、1253265 的控制日志和发布 manifest 也分别一致。1253248 的备注写有 “BOLT & PGO”，其 LLVM 日志第 738 行实际记录了批次 1 回退。 [1253246 控制日志](https://quickbuild.tizen.org/build/1253246/log) · [1253248 控制日志](https://quickbuild.tizen.org/build/1253248/log) · [输入和原文行号 1253246](../../tools/bolt/results/task210/1253246.json) · [输入和原文行号 1253248](../../tools/bolt/results/task210/1253248.json)

| QB | 冻结提交对应的分支 | 运行时间 |
| --- | --- | --- |
| 1253246 | `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | 5 小时 57 分 33 秒 |
| 1253248 | `sandbox/lhmax2025/llvm-pgo-bolt-release-20261208` | 5 小时 55 分 47 秒 |

| QB | 架构 | 成功包数 | llvm | 失败 | 阻塞 | 无法解析 |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| 1253246 | x86_64 | 264 | 成功 | 0 | 0 | 0 |
| 1253246 | aarch64 | 259 | 成功 | 0 | 0 | 0 |
| 1253246 | armv7l | 258 | 成功 | 0 | 0 | 0 |
| 1253248 | x86_64 | 264 | 成功 | 0 | 0 | 0 |
| 1253248 | aarch64 | 259 | 成功 | 0 | 0 | 0 |
| 1253248 | armv7l | 258 | 成功 | 0 | 0 | 0 |

两组的 aarch64、armv7l 加速包均实装 `patchelf-0.16.1-2.2`。四份 qemu-accel 日志第 158 行记录选中版本，第 350 行确认安装。 [1253246 GBS Reports](https://quickbuild.tizen.org/download/1253246/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/index.html) · [1253248 GBS Reports](https://quickbuild.tizen.org/download/1253248/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/index.html)

## 旧逻辑下的门禁记录

1253246 的 `pgo-prepare` 选中 D 的 `D-clang.profdata.xz` 与 `D-clang.fdata.xz`，构建中解压后的 SHA256 和大小与 manifest 一致。压缩身份、原始状态和 BOLT 摘要记录如下。 [资产身份](../../tools/bolt/results/task210/old-D-profile.json) · [1253246 LLVM worker 日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261209.035605/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt)

| D 资产 | 解压后字节数 | 解压后 SHA256 |
| --- | ---: | --- |
| profdata | 52,530,384 | `0c44aff4a54b07716e1946da621c8ccb635b28f4c21cc4e88c86648bbe5fe32b` |
| fdata | 190,871,634 | `30a056428480779fe05212b0a63cdc5ad1481ca876692eaa5cda90a71e6e34a0` |

| 1253246 Ninja 门禁 | 耗时 | worker | ninja_calls | 距 120 秒预算 | 违规 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 47.890 秒 | 4 | 60 | 72.110 秒 | 0 |
| 2 | 43.246 秒 | 4 | 60 | 76.754 秒 | 0 |

1253246 运行时审计通过，检查 405 个文件和 5,828 个归档成员，归档重试 0 次。1253248 出现 `PGO_PROFILE_FALLBACK`，无 profile Source 解包、profile-use 参数、PGO Ninja 门禁、PGO 运行时审计、`pgo-post` 和 8 GiB 重试参数。两组的 `-stale-threshold=5`、strip 和 BOLT post 门禁均通过。x86_64 LLVM 包分别耗时 5,074 秒和 5,181 秒。 [1253246 门禁原文](../../tools/bolt/results/task210/1253246.json) · [1253248 LLVM worker 日志](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261209.035648/builddata/buildlogs/standard/x86_64/succeeded/llvm.buildlog.txt) · [1253248 门禁原文](../../tools/bolt/results/task210/1253248.json)

| QB | N / M / S / U / Q | R | S/N |
| --- | --- | ---: | ---: |
| 1253246 | 19655 / 164410 / 0 / 1 / 601 | 0.005088% | 0.000000% |
| 1253248 | 23592 / 144038 / 23 / 1 / 383 | 0.101725% | 0.097491% |

## 分支更新

推送前保存两份旧头到 `refs/retained/llvm-pgo-bolt-ada9d62e` 和 `refs/retained/llvm-pgo-bolt-release-5ad2a9f7`。两次操作分别使用对应旧提交作为显式租约，推送上限均为 15 分钟。候选分支远端复查为 `02700c69a19afcd5b3ae0fb3a3fb3d75318f9f8a`，临时发布分支查询无记录。新候选相对旧测试提交只改 `packaging/llvm.spec`。 [保留 refs](../../tools/bolt/results/task210/retained.tsv) · [候选推送](../../tools/bolt/results/task210/push-candidate.txt) · [分支删除](../../tools/bolt/results/task210/push-delete.txt) · [前后核对](../../tools/bolt/results/task210/publication.json)

## 下一轮 QB

三组均使用 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`，冻结 LLVM 提交 `02700c69a19afcd5b3ae0fb3a3fb3d75318f9f8a`。Tizen-Base 组用于核对其 x86_64 是否按未定义 `_toolchain` 的规则走 D，以及实际 BOLT stale 结果。

| 项目 | 输入快照 | 附加变更 |
| --- | --- | --- |
| Tizen-Base-Toolchain | `tizen-base-toolchain_20261127.122133` | keyutils 361324，按 205 指定的 PS6。另加入 patchelf 364303，沿用 205 的 ARM 修复输入 |
| Tizen-Base-Dev | `tizen-base-dev_20261127.025007` | patchelf 364303，`3839c407bf2f72fe61d999508515838160235197` |
| Tizen-Base | `tizen-base_20261205.142324` | 无需另加 patchelf 364303，快照已含修复 |

Toolchain 固定输入快照的 manifest 仍指向修复前 patchelf，其两个 ARM 加速包的日志均安装 `0.16.1-1.11`。这解释了为什么复跑 Toolchain 时也带上 364303。Tizen-Base 的 `latest` 指向 `tizen-base_20261205.142324`，其 manifest 已指向 `3839c407bf2f72fe61d999508515838160235197`，两份 ARM 加速包日志第 350 行均实际安装 `0.16.1-3.5`。 [快照来源和安装行](../../tools/bolt/results/task210/rerun-snapshot-patchelf.json) · [Tizen-Base 最新公开快照](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base/latest/builddata/manifest/) · [205 的 Toolchain 实测](205_qb_audit.md)
