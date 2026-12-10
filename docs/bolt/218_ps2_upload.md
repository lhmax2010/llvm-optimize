# 218 · 365211 PS2 上传

**已上传并核对 [Gerrit 365211 PS2](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211/2)，提交 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`。** 两组 QB 均添加 Gerrit 365211 PS2。Toolchain 使用快照 `tizen-base-toolchain_20261127.122133`，附加 keyutils 分支 `sandbox/liushanshan/lld`。Base-Dev 使用快照 `tizen-base-dev_20261127.025007`，附加 patchelf Gerrit `364303`。LLVM 来源选 Gerrit 变更。QB 尚未触发。

## 上传与核对

推送前再次读取 `tizen_base`，分支头与候选父提交一致，为 `d690b3a182db27ea100b574c5b31c352ffc90aef`。直接上传了已验证的候选，tree 为 `7975a2334e353c8d90c0282259664ce6b828e4bc`，Change-Id 为 `I9d7f501f2482c0fb0048a86abd9ce6206b95fd47`。推送目标为 `refs/for/tizen_base`，超时设为 900 秒。 [推送前 refs](../../tools/bolt/results/task218/refs-pre-push.tsv) · [推送回执](../../tools/bolt/results/task218/push.txt) · [候选验证](217_ps2.md)

Gerrit 返回 `updated: 1`。按 Change-Id、项目和目标分支查询恰有一项，即 365211，状态为 `NEW`。WIP 查询返回零项，PS1 和 PS2 的远端 ref 已核对。Gerrit 自动清除了 PS1 的 `Code-Review+1` 和 `Verified+1`。本次没有发评论或投票。 [Gerrit 查询](../../tools/bolt/results/task218/gerrit-after.jsonl) · [WIP 查询](../../tools/bolt/results/task218/gerrit-wip.jsonl) · [远端 refs](../../tools/bolt/results/task218/refs-after.tsv) · [核对回执](../../tools/bolt/results/task218/verification.json)

| Patch set | 提交 |
| --- | --- |
| PS1 | `19c064831d35f2a3b6efe99991a63bffb3df2116` |
| PS2 | `67192b4ef0f409fe1853cb4f503f40ac4acebda0` |

## 后续项

维护技能的版本校验仍只接受 `N.N.N`。后续应改为与产品 helper 一致，对非空版本字符串做精确比较。 [维护技能的 manifest 校验](../../tools/skills/tizen-llvm-offline-profile/scripts/manifest.py#L60)
