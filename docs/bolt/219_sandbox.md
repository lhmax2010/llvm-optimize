# 219 · 365211 PS2 的 QB 分支

已创建 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`。远端头为 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`，与 [Gerrit 365211 PS2](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2) 的提交完全一致。Gerrit 只读查询确认变更仍为 `NEW`，最新 patch set 仍为 2。 [远端 refs](../../tools/bolt/results/task219/refs-after.tsv) · [Gerrit 查询](../../tools/bolt/results/task219/gerrit-after.jsonl)

## QB 参数

两组均将 LLVM 输入设为 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2`，提交应为 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`。

| 项目 | 快照 | 附加项 |
| --- | --- | --- |
| Tizen-Base-Toolchain | `tizen-base-toolchain_20261127.122133` | keyutils 分支 `sandbox/liushanshan/lld` |
| Tizen-Base-Dev | `tizen-base-dev_20261127.025007` | patchelf Gerrit `364303` |

## 推送核对

推送前，目标分支不存在。推送使用预期为空的租约创建分支，防止覆盖并行创建的分支。推送超时设为 900 秒，Gerrit 回执显示只创建了这一条分支。原提交对象直接用于推送。本次未发评论、投票或触发 QB。 [推送前 refs](../../tools/bolt/results/task219/refs-pre-push.tsv) · [推送回执](../../tools/bolt/results/task219/push.txt) · [核对回执](../../tools/bolt/results/task219/verification.json)
