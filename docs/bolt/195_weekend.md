# 195 · Base-Dev profile 与批次 2 周末计划

<!-- summary -->
最终基线候选已推送，head `6b06e0a95b49faecbe305481784e7f077a0e116b`。 周一用户需要在 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` 上按此 head 核对构建。Toolchain 快照 `tizen-base-toolchain_20261127.122133`，加入 Gerrit 361324。Base-Dev 快照 `tizen-base-dev_20261127.025007`。
<!-- /summary -->

195 接管 194 的等待时，194 的 G5-D 已通过，G6-D 尚未开始。195 重用原合并 profdata `0c44aff4a54b07716e1946da621c8ccb635b28f4c21cc4e88c86648bbe5fe32b`、重链 clang 和同构建根的私有运行库。两个接续服务没有重叠运行。 [194 的 G5 和准入记录](194_g5d_fix.md)

只读查询确认 364463 PS3 `d8c2616de0e78918ea0c8540f26262b1b430f1fc` 与 363570 PS4 `d690b3a182db27ea100b574c5b31c352ffc90aef` 都已合入。初查 `tizen_base` 指向 363570 PS4。与旧候选基线相比，只有 BOLT helper 的 364463 风格差异，没有 Clang 源码、编译参数、MLGO 模型或 spec 差异。B 启动时重新查询。 [初查完整 diff](../../tools/bolt/results/task195/initial-baseline.diff)

G6-D 保留 2 GiB、需要至少 16 GiB MemoryMax、BOLT 单线程。G7 和 G8 保留 4 GiB、至少 8 GiB。B 在 A 已推送时开始。若 A 至 2026-12-06 20:00 PST 尚未推送，B 以届时候选开始，并保留原 head。只做静态检查，不启动 V-T。C 只准备本地发布系列。

<!-- dynamic -->
## A：D 生成

| 阶段 | 结论 | 时间（PST） | MemoryMax（B） | 秒数 |
|---|---|---|---:|---:|
| G5-D | PASS | 2026-12-03T20:03:10-08:00 | 12181344256 | 3.766 |
| G6-D | PASS | 2026-12-04T07:34:31-08:00 | 21474836480 | 360.471 |
| G7-D | PASS | 2026-12-04T07:35:24-08:00 | 21258203136 | 41.903 |
| G8-D | PASS | 2026-12-04T07:37:20-08:00 | 21474836480 | 106.159 |

G7-D `-stale-threshold=5`，R=0.005088%，S/N=0.000000%。

新增 D 行时的快进 head `2cc2f3c439f087f54492d2aa6802d7d68a53149a`。
[D 的 profile 和推送收据](../../tools/bolt/results/task194/D-push.json)

## B：最终基线

状态 **PASS**。

基线 `d690b3a182db27ea100b574c5b31c352ffc90aef`，对照旧基线 `c30757b915c42602195df330a15fd8d1aad9142f`。

- Gerrit 364463 PS3 `d8c2616de0e78918ea0c8540f26262b1b430f1fc`，MERGED。
- Gerrit 363570 PS4 `d690b3a182db27ea100b574c5b31c352ffc90aef`，MERGED。

No Clang build-input changes; no new V-T build needed on the baseline delta alone.
[完整基线差异](../../tools/bolt/results/task195/baseline.diff)

旧 head `2cc2f3c439f087f54492d2aa6802d7d68a53149a` 保存在 `refs/retained/llvm-pgo-bolt-2cc2f3c4`。
[B 静态检查](../../tools/bolt/results/task195/candidate-static-checks.json) · [带 lease 的推送结果](../../tools/bolt/results/task195/B-published.json)

## C：评审材料

状态 **STOP**。

C 首错

~~~text
Running as unit: llvm-opt-task195-c.service; invocation ID: 609185a80e6a42f99b3867d251828a3d
Traceback (most recent call last):
  File "/home/linhao/Toolchain/development/llvm-optimize/archive/task195/release195.py", line 221, in <module>
    {'baseline': lambda: print(json.dumps(baseline(), indent=2)), 'B': publish_candidate, 'C': prep}[sys.argv[1]]()
  File "/home/linhao/Toolchain/development/llvm-optimize/archive/task195/release195.py", line 191, in prep
    assert git(src, 'diff', '--name-only', test + '^', test) == 'packaging/llvm.spec'
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError
Finished with result: exit-code
Main processes terminated with: code=exited/status=1
Service runtime: 255ms
CPU time consumed: 244ms
Memory peak: 512.0K
Memory swap peak: 0B
~~~

## D：LLVM 更新工作流

刷新工具和离线夹具在开发中。
