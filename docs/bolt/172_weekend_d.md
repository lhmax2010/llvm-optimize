# 172 · 周末配方变基与资格复核

## S · Gerrit 分支

| 分支 | 删除前提交 | 本地留存 | 结果 |
|---|---|---|---|
| refs/heads/sandbox/lhmax2025/llvm-pgo-only-20261125 | `7a54d3ff49841eb4753453813ed68d9f2e63d405` | refs/retained/llvm-pgo-only-20261125 | DELETED |
| refs/heads/sandbox/lhmax2025/llvm-pgo-bolt-20261125 | `4080f55abfc7c48097c9bd7fdbf9334e37c661af` | refs/retained/llvm-pgo-bolt-20261125 | DELETED |
| refs/heads/sandbox/lhmax2025/llvm-361624-ps6-fixes-20261126 | `e6baffc9a84ea930d366e9574ebe8557f243578a` | refs/retained/llvm-361624-ps6-fixes-20261126 | DELETED |
| refs/heads/sandbox/lhmax2025/llvm-361624-ps7-20261126 | `de305f2c4de2721c7aeb5a677cd0ee32c3be505c` | refs/retained/llvm-361624-ps7-20261126 | DELETED |

| 其他有本项目归属证据的分支 | 提交 | 用途 | 状态 |
|---|---|---|---|
| bolt_pgo | `7b05a13744d1cf81a5e9cff22a27eb037bf1b6a8` | 361395 PS5 验证 | 已上传 |
| llvm-pgo-bolt-20261127-2 | `a752ddf8e826ab70bffe2354619a7f9977513764` | 本轮更新目标 | 进行中 |

[分支证据](../../tools/bolt/results/task172/S-retained-commits.json) · [归属证据](../../tools/bolt/results/task172/S-other-proven-project-refs.json)

[删除输出与远端核对](../../tools/bolt/results/task172/S-delete-results.json)

## 0 · 预检与清理

171 核对单元已退出且状态为 success，未发停止信号。QB 1242771 的三架构结果均已取得，x86_64 失败，aarch64 和 armv7l 成功。 [原证据](171_qb_pgo_bolt.md)

起始 /home 可用 84,442,324,992 B。旧清理脚本由 `archive/task160/run` 计算 `ARCHIVE.parent.parent`，所得为工作区内的 `archive`，与实际工作区根相差一级，因而打印 `Unexpected workspace`。实际 W、B 的 realpath 与预期一致。

逐包读取并核对了 23 个 G4 RPM 的大小与 SHA256。按同设备、不跟随软链接、realpath 白名单及 lsof 检查，删掉 3 个条目、20,480 B。台账中的 7 个已完成构建根仍有根属主内容。所有 profile、RPM、私有根和证据保留。部分 root 目录对子目录的读取返回 Permission denied，所以普通账号的 du 结果是可读取下界。

复测 /home 可用 **80,482,369,536 B**，MemAvailable **27,495,206,912 B**。G4-D 准入 **272,154,457,695 B**，差 **191,672,088,159 B**。全量 du 已启动，此处保留当时的采样，等完成后追加前 15 项与未遍历占用估算。

新脚本本次未执行。它限定到 7 个已记录路径，核对工作区、路径、设备、inode、挂载与打开文件。锁定清单 SHA256 `652f05c455843f01627d68674b7de96244630120d784eb4f27a9f499bfad7f28`。脚本和清单在 `/home/linhao/Toolchain/development/llvm-optimize/archive/task172`。默认候选用 Tizen RPM 4.14.1 跑八组合，8/8 通过。

[清理记录](../../tools/bolt/results/task172/cleanup.json) · [RPM 台账](../../tools/bolt/results/task172/G4-retained-rpms.json) · [剩余清单](../../tools/bolt/results/task172/sudo-residuals.json) · [参数分词](../../tools/bolt/results/task172/0-helper-argv-result.json) · [df 与内存原值](../../tools/bolt/results/task172/0-post-cleanup.json)

## R · 基线与配方变基

Gerrit 最新 `tizen_base` 为 `de305f2c4de2721c7aeb5a677cd0ee32c3be505c`，等于已合入的 361624 PS7。祖先检查返回 0。

1240309 与 1242771 的 x86_64 日志列出相同的 122 个构建环境包。两者均使用 libgomp 14.2.0-1.6、LLVM/Clang 22.1.8-1.6，均未在安装清单列出独立 libomp。两者的 %install 都用 BUILDROOT 路径覆盖 CMAKE_INSTALL_PREFIX，在相同位置打印同三条 libgomp/libiomp5 权限报错，然后继续执行。OpenMP 的 CMake 自定义安装代码按 `$ENV{DESTDIR}` 加配置时目录生成链接。新基线用 `DESTDIR=%{buildroot}` 安装并清理冲突链接，解决了安装路径预期与自定义规则不一致的问题，实际构建仍待测。

1240309 正常结束。1242771 的 PGO Ninja 检查 0 违规，BOLT 真实输入 8 例通过。后者实际终止点是 24717 行的 `BOLT_GATE_FAILED: strip-all changed program headers or LOAD content`，24721 行记录 %install 退出失败。该门禁与 OpenMP 安装修复分别记录。
[环境包、输出行号和原文](../../tools/bolt/results/task172/R-qb-comparison.json) · [OpenMP 安装规则 437–446 行](../../tools/bolt/results/task172/R-openmp-CMakeLists.txt#L437)

新 R 为 `8a927a7a6d6f938bf0bcedd7c3631a4ffc4f1664`，T profile 集成为 `d68736d02099d9c3cd5badc048e4ff4b02d82495`。仅有一个文本冲突，保留了配方新增的 TIZEN_PGO_STATE 导出，紧接完整的基线 DESTDIR 安装和链接清理。其余提交自动合并。两次重放没有产生额外树变化，其中一个原为树不变的记录提交，一个是 R 已包含的参数分隔修复。基线相对 R 只增加批次 2 的开关、Source、门禁、转换器重试，及两个 runtime CMake 排除块。基线的 build-id、DESTDIR、shebang 修复和打包清单保留。

基线、R 和集成提交的 x86_64、aarch64、armv7l 展开全部通过。R 与集成提交各自 8/8 参数检查通过，技能 64/64 单测通过。静态 argv 可以验证 D 的 project 参数，尚待 D 产物才能验证双项目 manifest 的实际映射。

[变基收据](../../tools/bolt/results/task172/rebase-replay.jsonl) · [冲突原文](../../tools/bolt/results/task172/conflict-14afe1db411f.diff) · [R 的 spec diff](../../tools/bolt/results/task172/R-base-to-recipe-spec.diff) · [技能测试](../../tools/bolt/results/task172/R-skill-tests.log)
