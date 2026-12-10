# 212 · 批次 2 Gerrit 上传

**已上传 Gerrit [365211](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/365211)，PS1，提交 `19c064831d35f2a3b6efe99991a63bffb3df2116`。** Tizen-Base QB 选择项目 Tizen-Base 和快照 `tizen-base_20261205.142324`，加入 Gerrit 365211。QB 未触发。

## 提交检查

上传提交使用评审通过的 `06de4ccbf3bfed918a932fa54183a3570a3437d8` 的 READY tree `b58acaab195ca09ad9c5b53a93cda99fc5e1a4f9`。父提交与推送时的 `tizen_base` 头相同，为 `d690b3a182db27ea100b574c5b31c352ffc90aef`。与 209 已验证的树一致，沿用其 216 组 RPM 展开、参数检查 8/8 和回归 483/483 的结果。 [209 验证报告](209_toolchain_detection.md) · [READY 身份](../../tools/bolt/results/task212/prepared.json)

提交说明补充 T/D 的项目含义，以及 `_toolchain` 未定义的其他项目如何使用 D 和通过 stale 门禁核对。作者和提交者均为 Hao Lin，原签署行保留。Change-Id 为 `I9d7f501f2482c0fb0048a86abd9ce6206b95fd47`。说明及 2,891 条新增文本行的禁用词检查均为零。packaging 文本非 ASCII 为零，二进制压缩资产独立记录大小和 SHA256。 [提交说明差异](../../tools/bolt/results/task212/message.diff) · [提交身份](../../tools/bolt/results/task212/upload-identity.txt) · [文本检查](../../tools/bolt/results/task212/text-gate.json)

## 远端核对

Gerrit 只读查询显示状态 `NEW`，WIP 为 `false`。PS1 的远端 ref 与上传提交一致。

| Patch set | 提交 | 远端 ref |
| --- | --- | --- |
| 1 | `19c064831d35f2a3b6efe99991a63bffb3df2116` | `refs/changes/11/365211/1` |

[推送回执](../../tools/bolt/results/task212/push-review.txt) · [Gerrit 查询](../../tools/bolt/results/task212/gerrit-after.jsonl) · [WIP 查询](../../tools/bolt/results/task212/gerrit-wip.jsonl)


核对通过后，以旧头 `02700c69a19afcd5b3ae0fb3a3fb3d75318f9f8a` 为租约删除测试分支。旧提交保留在 `refs/retained/llvm-pgo-bolt-02700c69`，最终 `ls-remote` 确认分支已删除。 [删除回执](../../tools/bolt/results/task212/delete-sandbox.txt) · [保留 ref](../../tools/bolt/results/task212/retained.tsv) · [远端头](../../tools/bolt/results/task212/heads-after.tsv)

Tizen-Base 输入快照已经包含修复版 patchelf，其 aarch64、armv7l 加速包构建日志确认安装 `0.16.1-3.5`。Tizen-Base QB 只需添加本次 Gerrit 变更。 [快照 manifest 和软件包日志](../../tools/bolt/results/task210/rerun-snapshot-patchelf.json)

## Gerrit 评论草稿

评论草稿包含 211 的实测门禁和 Toolchain 基准数据，Tizen-Base 的结果留待该轮 QB。 [211 审计](211_upload.md) · [英文草稿](../../tools/bolt/results/task212/gerrit-comment-draft.txt)

```text
Enable Clang PGO by default on x86_64 and select the profile pair
from the initial _toolchain value. Clang selects the
Tizen-Base-Toolchain pair. An undefined value selects the
Tizen-Base-Dev pair, including Tizen-Base, Base-X and Base-SC if
their value is undefined. Other defined values keep the baseline
build. Define _without_clang_pgo to disable PGO. ARM keeps the
baseline configuration.

The build verifies the READY manifest and asset digests, checks
Ninja commands with the Clang driver before the build and after BOLT
reconfiguration, and audits the runtime dependencies in the package.
The BOLT stale limits stay at five percent for both ratios, and the
strip check preserves the loaded image.

Tizen-Base-Dev: https://quickbuild.tizen.org/build/1254243
The build passed. Selected the D profile pair.
BOLT stale R was 0.005088% and S/N was 0.000000%.
The two Ninja checks took 46.936 s and 43.121 s.

Tizen-Base-Toolchain: https://quickbuild.tizen.org/build/1254245
The build passed with the pending keyutils fix for lld. Selected the T profile pair.
BOLT stale R was 0.010176% and S/N was 0.005088%.
The two Ninja checks took 53.750 s and 79.410 s.

Tizen-Base QB: <pending>

In the Toolchain benchmarks, PGO with BOLT reduced compilation CPU
time by 17-20% against unoptimized Clang and by about 4% against
BOLT alone. The compiled object files were byte-for-byte identical.
Base-Dev benchmark results are pending.
```
