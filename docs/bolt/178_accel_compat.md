# 178 · ARM clang-accel 与 PGO+BOLT 兼容性

**五种 BOLT 单参数试验均未解决问题。** 每种都通过 BOLT 过期门禁和产品 strip 门禁，但优化代码仍超出原 .text，且经 QB 的 patchelf 0.16.1 改写解释器后退出 139。对 QB 1244197 原始 clang 改用上游 patchelf 0.19.3，程序头映射正确，能正常启动，3 个小输入和 8 个实际输入的对象逐字节一致。 [0.19.3 实测](../../tools/bolt/results/task178/new-patchelf/result.json)

## 生成链和维护方

- Gerrit 项目 **platform/upstream/qemu-accel** 的 qemu-accel 源码包生成 clang-accel。QB 使用 d1efa2a638768b7083a1e6572bdfbba7340df7bf，生成 clang-accel-x86_64-aarch64-0.4-2.2 和 clang-accel-x86_64-armv7l-0.4-2.2。packaging/pre_checkin.sh 从 qemu-accel.spec.in 生成 qemu-accel-aarch64.spec、qemu-accel-armv7l.spec 等。[Gerrit 项目](https://review.tizen.org/gerrit/admin/repos/platform/upstream/qemu-accel) · [生成脚本](../../tools/bolt/results/task178/qemu-pre-checkin.sh.txt)
- Gerrit refs/meta/config 将项目列入 **SCM / Build**，Owner 为 **park <sk7.park@samsung.com>**，继承 scm/acls/domain_scm/build 的 ACL。QB 所用提交来自 DongHun Kwak，clang-accel 收集 lld 的近期改动来自 Dongkyun Son。 [项目配置](../../tools/bolt/results/task178/qemu-project-config.txt) · [提交记录](../../tools/bolt/results/task178/qemu-history.txt)
- QB 生成的 aarch64 spec 第 415 行执行 `cp -aL $binary $outfile`，第 420–422 行对副本执行 `patchelf --set-interpreter /emul/usr/lib64/ld-linux-x86-64.so.2`。第 425–430 行只改写绝对 RUNPATH，clang 的 `$ORIGIN/../lib64` 保持原样。基模板相应复制与解释器改写位于第 411、417 行。 [QB spec 原文](../../tools/bolt/results/task178/qb-qemu-accel-aarch64.spec.txt#L415)
- Worker 使用 Tizen 发布的 **patchelf-0.16.1-1.10.x86_64**，VCS 为 platform/upstream/patchelf#c3c65fdd0e57a845cdef3b0c6dc74c5288130aa4。本机利用 1244197 发布仓库中的 RPM 复演，工具 SHA256 已记录。 [worker 原文](../../tools/bolt/results/task178/qb-patchelf-worker.txt) · [RPM 与工具身份](../../tools/bolt/results/task178/identities.json)

## 两份发布 ELF 与 0.16.1 复现

| 发布 clang | 程序头 / LOAD | 原代码 LOAD 的文件 / 虚拟起点 | 新 R E LOAD 的文件 / 虚拟起点 | 新 LOAD 长度与内容 |
| --- | --- | --- | --- | --- |
| 1244197 PGO+BOLT | 13 / 5 | 0x27bc3c0 / 0x27bd3c0 | 0x7800000 / 0x7a00000 | 0x5b2ab34，含 .text、.text.cold 和只读元数据 |
| 1241535 PS7 仅 BOLT | 13 / 5 | 0x2789bc0 / 0x278abc0 | 0x8600000 / 0x8600000 | 0xb76a38，含异常表和只读数据，实际 .text 和 .text.cold 留在原代码 LOAD |

两套原代码 LOAD 均按 0x1000 对齐，新 LOAD 均按 0x200000 对齐。两侧程序头表都在新 LOAD 中，原表的 p_vaddr − p_offset 在 PGO+BOLT 上为 0x200000，PS7 为零。 [PGO+BOLT readelf -lW](../../tools/bolt/results/task178/pgo-bolt-programs.txt) · [PS7 readelf -lW](../../tools/bolt/results/task178/ps7-programs.txt)

patchelf 0.16.1 的 PIE 路径从旧 PT_PHDR 计算基址，将程序头表移到文件 0x40 后仍沿用该基址。新表被首个 LOAD 覆盖，应映射到 0x40。PGO+BOLT 被写成 0x200040，PS7 恰好写成正确的 0x40。用同一 Tizen patchelf 改写两份原始发布 clang，分别与已发布的两份对应加速 ELF 逐字节一致。PGO+BOLT 启动退出 139，PS7 退出 0。 [0.16.1 源码](https://github.com/NixOS/patchelf/blob/0.16.1/src/patchelf.cc#L660) · [双样本实测](../../tools/bolt/results/task178/layout-controls.json)

上游 0.19.2 修复了 strip 后再次重写时的 ELF 头映射问题，0.19.3 又修复了重复重写后的 PHDR 覆盖问题。这里的准确故障由本地复现验证。0.19.3 对照用发行标签编译单独的 patchelf 工具，对已发布的 1244197 原始 clang 副本执行同一改解释器命令，映射正确，3/3 小对象和 8/8 实际输入对象逐字节一致。真实 ARM buildroot 的验收仍需用修复工具重打两种加速包。 [上游 PR #667](https://github.com/NixOS/patchelf/pull/667) · [上游发行说明](https://github.com/NixOS/patchelf/blob/0.19.3/ChangeLog.md) · [启动与对象证据](../../tools/bolt/results/task178/new-patchelf/result.json)

## BOLT 单参数试验

本地产品参数对照需要 **81,490,190 B**，原 .text 可用 **80,773,998 B**，差 **716,192 B**。QB 未公开独立的 BOLT 重写日志，该精确差额来自本地重放。

使用保留的 T G5 PGO 重链件 clang-with-relocs、同一 T fdata 和产品 BOLT argv。实验 ELF 的 SHA256 与 QB 中间重链件不同。fdata 的 SHA256 由 T manifest 和 QB 1244197 第 755 行的验收信息核对。QB 重写结果另有一个 profile_sha256 字段，它取自 helper 内固定的仅 BOLT 常量，不用于证明本次 T profile 身份。每次只增补或替换一个选项，过期门禁阈值保持 5。 [输入身份](../../tools/bolt/results/task178/rewrite-inputs.json) · [产品 argv](../../tools/bolt/results/task178/cases/control/argv.json)

| 选项 | 超原 .text（B） | R / S/N | strip | 0.16.1 启动 | 3+8 对象 | CPU 时间比 vs QB（95% CI） |
| --- | ---: | --- | --- | --- | --- | --- |
| `产品参数（本地对照）` | 716,192 | 0.005088% / 0.000000% | PASS | 139 | 被启动失败阻断 | 布局对照 |
| `--align-text=4096` | 445,856 | 0.005088% / 0.000000% | PASS | 139 | 被启动失败阻断 | 0.9815 [0.9785, 0.9843] |
| `--align-functions=32` | 1,594,496 | 0.005088% / 0.000000% | PASS | 139 | 被启动失败阻断 | 0.9790 [0.9760, 0.9818] |
| `-split-all-cold=false` | 715,680 | 0.005088% / 0.000000% | PASS | 139 | 被启动失败阻断 | 0.9788 [0.9752, 0.9824] |
| `--no-huge-pages` | 445,856 | 0.005088% / 0.000000% | PASS | 139 | 被启动失败阻断 | 0.9968 [0.9951, 0.9985] |
| `--hot-functions-at-end` | 2,198,720 | 0.005088% / 0.000000% | PASS | 139 | 被启动失败阻断 | 0.9797 [0.9763, 0.9829] |

所有候选的 N/M/S/U/Q 为 19654/164403/0/1/600。BOLT 输出按产品 helper 做分离调试符号、strip、RPATH、debuglink，再对副本执行加速包命令。no-huge-pages 缩小了错误的 PHDR 偏差，改写后的地址仍为 0x89040。 [各候选原始日志与回执](../../tools/bolt/results/task178/cases/)

## 单核配对测量

由于旧 patchelf 改写后的文件无法启动，性能测量使用每个候选通过产品 strip 和 debuglink 后的未改写文件。这测的是 BOLT 选项本身的速度，打包后对象验收另列。沿用 168 的 30 个 TU、同一性能核、固定路径及加载器。预热一轮，正式五轮，每轮轮换顺序，按同轮同 TU 的 CPU 时间比值做配对与按 TU 重抽样。参考为 QB 1244197 的实际 x86_64 clang。

| 变体 | 每轮 CPU 中位数（秒） | Wilcoxon p | 与 QB 对象一致 |
| --- | ---: | ---: | ---: |
| QB | 59.930 | 参考 | 参考 |
| --align-text=4096 | 59.167 | 1.863e-09 | 150/150 |
| --align-functions=32 | 59.040 | 1.863e-09 | 150/150 |
| -split-all-cold=false | 59.135 | 1.863e-09 | 150/150 |
| --no-huge-pages | 59.742 | 0.001583 | 150/150 |
| --hot-functions-at-end | 59.218 | 1.863e-09 | 150/150 |

[完整统计和逐轮记录](../../tools/bolt/results/task178/benchmark/result.json)

验证在保留产物和工作区副本中执行。配方和 Gerrit/QB 保持原样。
