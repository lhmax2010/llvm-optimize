# 215 · 主机验证脚本

**结论：维护者可以用下列三条固定命令完成准备、双项目 dry-run 和指定项目的真实运行。** 本机使用已有的 T/D 快照、实际 build.conf、sysroot 和产品 revision 运行 Phase 1，两组共六项均通过。全套单测 **107/107 通过**。真实 GBS 构建仍待 Native Server 验证。 [技能入口](../../tools/skills/tizen-llvm-offline-profile/SKILL.md) · [新主机指南](../../tools/skills/tizen-llvm-offline-profile/references/new-host.md) · [Phase 1 终端输出](215/phase1-terminal.txt) · [单测输出](215/unit-tests.txt)

```sh
mkdir -p -- "$WORKSPACE" && (test -s "$WORKSPACE/host_verify.py" || (curl -fsSL https://raw.githubusercontent.com/lhmax2010/llvm-optimize/bolt-v4/tools/skills/tizen-llvm-offline-profile/scripts/host_verify.py -o "$WORKSPACE/host_verify.py.part" && mv -- "$WORKSPACE/host_verify.py.part" "$WORKSPACE/host_verify.py")) && python3 -B "$WORKSPACE/host_verify.py" setup --workspace "$WORKSPACE" --llvm-source "$LLVM_SOURCE" --llvm-revision "$LLVM_REVISION" --t-snapshot "$T_SNAPSHOT" --d-snapshot "$D_SNAPSHOT" --name "$MAINTAINER_NAME" --email "$MAINTAINER_EMAIL"
python3 -B "$WORKSPACE/host_verify.py" dryrun --workspace "$WORKSPACE"
python3 -B "$WORKSPACE/host_verify.py" run --workspace "$WORKSPACE" --project "$PROJECT"
```

维护者在交付命令时填写变量。 `WORKSPACE` 是规范绝对路径，`LLVM_SOURCE` 是获准读取的仓库 URL 或工作区内仓库，`LLVM_REVISION` 为完整提交号，`T_SNAPSHOT` 与 `D_SNAPSHOT` 为各自的快照 ID，`MAINTAINER_NAME` 和 `MAINTAINER_EMAIL` 为本地仓库身份，`PROJECT` 为维护者指定的 T 或 D。ClineSR 执行前两条即可回报主机验证。脚本把每步的状态、首错和日志路径写到 `$WORKSPACE/reports/refresh-verification.md`，未执行项显示 `not run`。 [生成的报告](215/refresh-verification.md)

## 执行与失败核对

| 命令 | 自动执行 | 本次核对 |
| --- | --- | --- |
| `setup` | 校验系统工具，稀疏检出证据分支，逐个验证训练输入，准备两份快照与 sysroot，检出指定 LLVM revision，核对或创建本地 GBS refs，验证仓库级身份，再生成配置 | 夹具覆盖九步各自失败即退出。指定缺工具、SHA256 不符、快照不可达、revision 不存在及缺失导出分支无法创建。重复运行验证本地 checkout、refs、身份与配置复用。配置夹具覆盖 Release 和实际 Clang resource 目录 |
| `dryrun` | 按 T、D 顺序运行 `check`、真实 `preflight`、`generate --dry-run`，首错停止 | PASS 和 FAIL 均有夹具。本机六次驱动调用通过，每项目保留完整八阶段计划 |
| `run` | 重跑 preflight，再由同一驱动等待资源和执行阶段。每次等待打印原因和 UTC 复测时间。结束后调用 `report` | 成功路径和 BOLT 门禁失败均有夹具。失败夹具保留产品首错，并验证 `RUN FAIL`、失败阶段和 cgroup 峰值证据写入报告 |

缺失的 `offline-export` 与 `upstream/<version>` 只在工作区内的私有 checkout 创建于指定 revision。已有 refs 必须在其历史中。配置使用 spec 的 Release 与实际提取的 Clang 资源目录。设置独立的报告与阶段日志后，脚本无需向任何远端写入。这次没有改动产品仓库或启动完整包构建，也没有在本机另行执行真实 `setup` 或 `run`。

## 本机 Phase 1 证据

LLVM 实际 revision 为 `19c064831d35f2a3b6efe99991a63bffb3df2116`。T、D 的 `check` 都识别到首次运行没有上次的输入收据。真实 preflight 校验现有输入和本机准入状态，dry-run 分别列出八个阶段且 `executes_builds=false`。归档中的工作区绝对路径替换为 `$WORKSPACE`，其余输出保留。

| 项目 | 快照 | MemAvailable（B） | 可用空间（B） | G1/G4 准入 | G6 准入 |
| --- | --- | ---: | ---: | --- | --- |
| T | `tizen-base-toolchain_20261127.122133` | 13,916,270,592 | 174,501,388,288 | 等待 | 等待 |
| D | `tizen-base-dev_20261127.025007` | 13,344,813,056 | 174,499,901,440 | 等待 | 等待 |

- T — [check](215/T-check.txt) · [preflight](215/T-preflight.txt) · [generate --dry-run](215/T-dry-run.txt)
- D — [check](215/D-check.txt) · [preflight](215/D-preflight.txt) · [generate --dry-run](215/D-dry-run.txt)
