# 196 · 工作区快速清理

普通账号清理后，`/home` 可用 **100,835,483,648 B（93.91 GiB）**，相对删除前净增加 **59,559,632,896 B（55.47 GiB）**。保留并核对了 94 个文件。待提权脚本有 8 条路径，预计 **18,369,024,000 B（17.11 GiB）**（可读部分下限，权限不允许估算全部）。

## 批次与磁盘

| 批次 | 删除前可用（B） | 删除后可用（B） | 净增（B） |
|---|---:|---:|---:|
| user-build-trees | 41,275,850,752 | 85,838,655,488 | 44,562,804,736 |
| interrupted-and-restart | 85,838,655,488 | 92,560,748,544 | 6,722,093,056 |
| restart-user-build-trees | 92,553,920,512 | 93,574,361,088 | 1,020,440,576 |
| restart-archive-dirs | 93,567,803,392 | 100,835,684,352 | 7,267,880,960 |
| restart-temp-build-dirs | 100,835,672,064 | 100,835,483,648 | -188,416 |

净增取共享文件系统 `df` 两次读数之差。中断与接续之间的差额包含重启和同期文件系统活动，无法全归因于本任务。普通账号删除前后原文如下。

~~~text
Filesystem         1B-blocks          Used   Available Use% Mounted on
/dev/sda1      1967844950016 1826532487168 41275850752  98% /home
Filesystem         1B-blocks          Used    Available Use% Mounted on
/dev/sda1      1967844950016 1766972854272 100835483648  95% /home
~~~

## 安全核对

项目单元无 active 或 activating 状态。已扫描当前账号 154 个进程的 `cwd` 和 `fd`。不可读项分别为 14 个 cwd 与 14 个 fd 目录。仅按可读条目判断占用。接续前重新核验了全部保留文件的 SHA256，并重新检查项目单元、进程引用和挂载。
有挂载点而跳过的范围 0 个，发现进程引用而跳过的范围 0 个。未找到可确认归属本项目的 `/tmp` 条目。

[进程与挂载记录](../../tools/bolt/results/task196/safety.json) · [完整删除计划与保留路径](../../tools/bolt/results/task196/plan.json) · [逐路径执行结果](../../tools/bolt/results/task196/batches.json) · [接续计划](../../tools/bolt/results/task196/resume-plan.json)

## 已删除目录与文件

- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/home/abuild/rpmbuild/BUILD`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/home/abuild/rpmbuild/BUILDROOT`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/night-20261105/toolchain/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/home/abuild/rpmbuild/BUILD`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/night-20261105/toolchain/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/home/abuild/rpmbuild/BUILDROOT`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/rebase-359934-20261111-r6/basedev/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/home/abuild/rpmbuild/BUILD`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/rebase-359934-20261111-r6/basedev/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/home/abuild/rpmbuild/BUILDROOT`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/rebase-359934-20261111-r6/toolchain/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/home/abuild/rpmbuild/BUILD`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G-config`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G-profiles`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/bootstrap-clang.txt`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/build.conf`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/driver-home`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/export`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/export.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/g1-clang.json`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/g1.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/gbs-driver`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0/home/abuild/rpmbuild/BUILD`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/gbs.conf`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/installed-rpms.tsv`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/instrumented.diff`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/prep.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1-D-transient-name-attempt.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G2-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/admitted.json`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/bootstrap-clang.txt`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/build.conf`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/driver-home`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/export`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/export.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/gbs-command.json`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/gbs-driver/local/repos`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/gbs-driver/local/sources`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/gbs.conf`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/gbs.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/installed-rpms-final.tsv`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/installed-rpms.tsv`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/prep.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G-config/libstdc++-devel-14.2.0-1.13.aarch64.rpm`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G-config/libstdc++-devel-14.2.0-1.14.armv7l.rpm`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G-config/training.json`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G-profiles`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G2-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G3-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/build.conf`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/driver-home`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/gbs-root/local/repos`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/gbs-root/local/sources`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/gbs.conf`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/gbs.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/smoke`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G-config`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G-profiles`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/build.conf`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/driver-home`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/export`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/export.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/gbs-root/local/repos`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/gbs-root/local/sources`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/gbs.conf`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/gbs.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/preflight-rpm-original.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/preflight-rpm.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/preflight.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4-D-samples.jsonl`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4-preflight-first.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4-preflight-samples.jsonl`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4-preflight.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G5`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G5-D-samples.jsonl`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G5-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G-config`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G-profiles`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G5-D-samples.jsonl`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G5-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G6-D-samples.jsonl`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G6-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G7-D-samples.jsonl`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G7-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G8-D-attempt-1/integration-checks-1`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G8-D-attempt-1/paired`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G8-D-attempt-1/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G8-D-samples.jsonl`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/G8-D.service.log`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task194/run/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261014-cmake-recovery/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261014-fallback/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261014-finish/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261014-no-reinstall/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261014-relink-first/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261014-rpm-env/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261014-simplify/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261014-text-proof/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261014-wednesday/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261015-review2/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261015-review4/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261015-reviewfinish/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261015-reviewfix/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261015-target-perf/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261019-disk-diagnostics/tmp`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/night-20261103/basedev/gbs-root/local/BUILD-ROOTS`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/night-20261103/toolchain/gbs-root/local/BUILD-ROOTS`
- `/home/linhao/Toolchain/development/llvm-optimize/temp/weekend99-replay-20261114/build`

## 保留产物

已复制 12 个 G4-D x86_64 成品 RPM、G7-D 合格的 clang、G5-D 私有运行库和工具、T/D 两套未压缩 profile，以及收据引用的日志和配置。RPM、clang、运行库与 profile 均按原收据或 manifest 核对 SHA256。源 RPM 不在 x86_64 基准包集合内。
保留了 `archive/task195`、原 Git 对象和 refs、已注册工作树、快照缓存、`temp/review-session`、`temp/keep-baselines`，以及训练和基准输入目录。带受保护子目录的 `run` 分目录清理，保留父目录和受保护子目录。
[保留清单与 SHA256](../../tools/bolt/results/task196/artifacts.tsv) · [23 个训练输入与 177 个基准 TU](../../tools/bolt/results/task196/protected-inputs.json)

## 待提权脚本

脚本只接受清单中的绝对路径，逐项校验 realpath。存在挂载点时在开始删除前退出。通过预检后才以 `rm -rf --one-file-system` 处理，最后运行 `df -h /home`。脚本通过 `bash -n`。

[脚本副本](../../tools/bolt/results/task196/sudo-clean-196.sh) · [空间估算](../../tools/bolt/results/task196/sudo-estimates.json)

- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run/G1/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0`

- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/D-run-native/G1/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0`

- `/home/linhao/Toolchain/development/llvm-optimize/archive/task187/V-T-validation/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0`

- `/home/linhao/Toolchain/development/llvm-optimize/archive/task190/run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0`

- `/home/linhao/Toolchain/development/llvm-optimize/archive/task193/run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0`

- `/home/linhao/Toolchain/development/llvm-optimize/temp/night-20261105/toolchain/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0`

- `/home/linhao/Toolchain/development/llvm-optimize/temp/rebase-359934-20261111-r6/basedev/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0`

- `/home/linhao/Toolchain/development/llvm-optimize/temp/rebase-359934-20261111-r6/toolchain/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0`

普通账号清理原始日志保留在 `/home/linhao/Toolchain/development/llvm-optimize/archive/keep-196/rm.log`，7,595,727 B，SHA256 `2a793ac9e8063eb031f0edcdf9fe7d7f4259fa0711aef6cf8a914984d854ce23`。
