# 206 · 工作区清理

普通账号清理了 3265 个计划路径。`/home` 可用空间从 **70,331,752,448 B** 升至 **289,388,896,256 B**，净增 **219,057,143,808 B（204.01 GiB）**。另有 9 个权限残留，脚本可见部分预计 **5,092,663,296 B（4.74 GiB）**。

| 批次 | 删除前可用 B | 删除后可用 B | 净增 B |
|---|---:|---:|---:|
| 归档 | 70,331,752,448 | 160,768,757,760 | 90,437,005,312 |
| 临时目录 | 160,768,610,304 | 280,622,383,104 | 119,853,772,800 |
| 其他工作区路径 | 280,622,260,224 | 289,388,896,256 | 8,766,636,032 |

每批净增和总净增各取对应起止的 `df -B1 /home` 读数差。批次之间可用空间有少量变化。

```text
Filesystem         1B-blocks          Used   Available Use% Mounted on
/dev/sda1      1967844950016 1797476585472 70331752448  97% /home
Filesystem         1B-blocks          Used    Available Use% Mounted on
/dev/sda1      1967844950016 1578419441664 289388896256  85% /home
```

[预先提交的 KEEP/DELETE 计划（`6191144c`）](../../tools/bolt/results/task206/plan.tsv) · [已清除路径](../../tools/bolt/results/task206/deleted.tsv) · [跳过的路径](../../tools/bolt/results/task206/skipped.tsv) · [磁盘逐批原始读数](../../tools/bolt/results/task206/progress.json)

## 范围与保留验证

删除前检查 `llvm-opt-*` 单元。205 的状态为 `inactive`，工作目录和证据保留在 `archive/task205`。扫描了本账号 141 个进程，有 158 项 cwd/fd 查询因权限不可读。可读的 cwd/fd 查询没有命中删除路径。工作区挂载点 0 个。保留计划中识别的 186 个其他 Git 仓库或 worktree。候选仓库与工作区的 ref 清单在普通账号清理前后逐项一致。

| 核对项 | 结果 |
|---|---|
| G2 训练输入 | 23/23 路径和大小一致，SHA256 抽查 6 项一致 |
| 168 基准 TU | 177/177 路径和大小一致，SHA256 抽查 6 项一致 |
| keep-196 | 94 份收据文件路径和大小一致，SHA256 抽查 6 项一致 |
| review-session | 35 个文件，清理前后 SHA256 清单一致 |
| READY | `aa95eb412fb9040d1657b46a15eac1c3f0f1d8db` 可读，候选 refs 保留 |
| profile 工作流 | refresh.py 及其测试夹具 SHA256 一致 |

[清理前核对](../../tools/bolt/results/task206/retained-before.json) · [清理后核对](../../tools/bolt/results/task206/retained-after.json) · [计划安全记录](../../tools/bolt/results/task206/safety.json) · [删除前复核](../../tools/bolt/results/task206/execution-safety.json)

## 权限残留

9 条明确路径。4 条受权限或超时影响，仅统计可读部分，因此总估算可能偏低。脚本在执行时先查挂载点，再核对路径、当时仍打开的文件和 Git 归属。

```bash
sudo /usr/bin/bash /home/linhao/Toolchain/development/llvm-optimize/temp/sudo-clean-206.sh
```

脚本已通过 Bash 和 Python 语法核对。SHA256 为 `3f04c07a24b3d2398d9b94b61665ca45f98103ff5bcc210a03f5bd2d7fce62b3`。

[脚本](../../tools/bolt/results/task206/sudo-clean-206.sh) · [路径、权限和估算](../../tools/bolt/results/task206/sudo-residuals.json)
