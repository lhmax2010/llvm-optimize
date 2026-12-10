# 222 · 技能收尾、PS2 QB 与 PGO 匹配度量

A 已完成，技能提交 `58f5ce4eeb001e702323fd60328d3cfe80adfb20`，测试 112/112。 B 的 Base-Dev 1255391 与 Toolchain 1255392 审计结果为 PASS / PASS。 两组英文 QB 结果见 [可粘贴文本](../../tools/bolt/results/task222/qb/gerrit-qb-result.txt)。 C 通过 7/7 个 Tizen Clang 22.1.8 小程序用例，技能测试 120/120。未修改时为 0，热函数错配为 1000/8003（12.495314%），冷函数为 1/8003（0.012495%）。 D 跳过，磁盘距准入线差 175,351,367,263 B。 [A 测试原文](../../tools/bolt/results/task222/skill-tests.txt)

```text
Tizen-Base-Dev QB passed on all three architectures, with profile pair D, BOLT stale R 0.005088% and S/N 0.000000%, and Ninja checks in 49.498 s and 43.455 s. https://quickbuild.tizen.org/build/1255391
Tizen-Base-Toolchain QB passed on all three architectures, with profile pair T, BOLT stale R 0.010176% and S/N 0.005088%, and Ninja checks in 52.406 s and 74.661 s. https://quickbuild.tizen.org/build/1255392
```

## A · 维护技能

统一非空 LLVM 版本的精确字符串比较，保留 `22.1.8.1` 和 `22.1.8~rc1`。导出标签将 Git 不允许的版本字符转义，RPM 和 manifest 继续使用原始版本。Native Server 与 ClineSR 的验证输入固定为 365211 PS2，提交 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`，ref 为 `refs/changes/11/365211/2`。启动器在本地缺少该提交时按 ref 获取并核对完整提交号。 [技能入口](../../tools/skills/tizen-llvm-offline-profile/SKILL.md) · [新主机指南](../../tools/skills/tizen-llvm-offline-profile/references/new-host.md)

## B · PS2 QB 审计

| QB | 项目 | 状态 |
| --- | --- | --- |
| [1255391](https://quickbuild.tizen.org/build/1255391) | Tizen-Base-Dev | Successful |
| [1255392](https://quickbuild.tizen.org/build/1255392) | Tizen-Base-Toolchain | Successful |

### QB 1255391 · Tizen-Base-Dev

构建提交为 llvm `67192b4ef0f409fe1853cb4f503f40ac4acebda0`，patchelf `3839c407bf2f72fe61d999508515838160235197`。

工作控制日志提交核对 通过。快照 `tizen-base-dev_20261127.025007`。 [原文索引与完整门禁摘录](../../tools/bolt/results/task222/qb/1255391/audit.json)

| 架构 | LLVM | 成功数 | 失败 | 阻塞 | 无法解析 |
| --- | --- | ---: | --- | --- | --- |
| x86_64 | succeeded | 264 | 无 | 无 | 无 |
| aarch64 | succeeded | 259 | 无 | 无 | 无 |
| armv7l | succeeded | 258 | 无 | 无 | 无 |

- x86_64 qemu-accel-aarch64 使用 patchelf 0.16.1-2.2。 [原文](https://quickbuild.tizen.org/download/1255391/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/logfiles/standard/x86_64/qemu-accel-aarch64.txt)

- x86_64 qemu-accel-armv7l 使用 patchelf 0.16.1-2.2。 [原文](https://quickbuild.tizen.org/download/1255391/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/logfiles/standard/x86_64/qemu-accel-armv7l.txt)

选用 D profile。版本检查 PASS，manifest 与包版本均为 22.1.8 时通过。 profdata SHA256 `0c44aff4a54b07716e1946da621c8ccb635b28f4c21cc4e88c86648bbe5fe32b`，fdata SHA256 `30a056428480779fe05212b0a63cdc5ad1481ca876692eaa5cda90a71e6e34a0`。 构建时长 5066 秒。

| Ninja 门禁 | 秒 | worker | ninja_calls | 距 300 秒余量 | 违规 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 49.498 | 4 | 60 | 250.502 | 0 |
| 2 | 43.455 | 4 | 60 | 256.545 | 0 |

运行时审计 PASS，检查 405 个文件和 5828 个归档成员。

BOLT stale N/M/S/U/Q 为 19655 / 164410 / 0 / 1 / 601，R 为 0.005088%，S/N 为 0.000000%。 strip PASS。 ARCHIVE_MEMBER_RETRY 0 次。

旧 manifest 状态、UNQUALIFIED 和 PGO_MATCH 均未出现。 普通日志字段 status 出现 9 次，其中包括仍有效的门禁结果字段。

### QB 1255392 · Tizen-Base-Toolchain

构建提交为 llvm `67192b4ef0f409fe1853cb4f503f40ac4acebda0`，keyutils `0a9e43517f714749ef64c40865789ce6a78d6707`。

工作控制日志提交核对 通过。快照 `tizen-base-toolchain_20261127.122133`。 [原文索引与完整门禁摘录](../../tools/bolt/results/task222/qb/1255392/audit.json)

| 架构 | LLVM | 成功数 | 失败 | 阻塞 | 无法解析 |
| --- | --- | ---: | --- | --- | --- |
| x86_64 | succeeded | 264 | 无 | 无 | 无 |
| aarch64 | succeeded | 259 | 无 | 无 | 无 |
| armv7l | succeeded | 258 | 无 | 无 | 无 |

- x86_64 qemu-accel-aarch64 使用 patchelf 0.16.1-1.13。 [原文](https://quickbuild.tizen.org/download/1255392/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/logfiles/standard/x86_64/qemu-accel-aarch64.txt)

- x86_64 qemu-accel-armv7l 使用 patchelf 0.16.1-1.13。 [原文](https://quickbuild.tizen.org/download/1255392/html/GBS%20Reports@%5E@standard-armv7l:aarch64:x86_64/logfiles/standard/x86_64/qemu-accel-armv7l.txt)

选用 T profile。版本检查 PASS，manifest 与包版本均为 22.1.8 时通过。 profdata SHA256 `39171c4a5fcb6166ac86d6d47ad16c7890527a73e66c26f035fb910288f496aa`，fdata SHA256 `ca204830fa20c451ea9ebec6f50eb31c40f0be1b13445e9be6f90ab253b5f99a`。 构建时长 9991 秒。

| Ninja 门禁 | 秒 | worker | ninja_calls | 距 300 秒余量 | 违规 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 52.406 | 4 | 60 | 247.594 | 0 |
| 2 | 74.661 | 4 | 60 | 225.339 | 0 |

运行时审计 PASS，检查 405 个文件和 5828 个归档成员。

BOLT stale N/M/S/U/Q 为 19654 / 164410 / 1 / 1 / 600，R 为 0.010176%，S/N 为 0.005088%。 strip PASS。 ARCHIVE_MEMBER_RETRY 1 次。

旧 manifest 状态、UNQUALIFIED 和 PGO_MATCH 均未出现。 普通日志字段 status 出现 10 次，其中包括仍有效的门禁结果字段。

[观察记录](../../tools/bolt/results/task222/qb/observations.json)

## C · PGO 匹配度量小程序验证

LLVM 22.1.8 的诊断开关为 `-pgo-warn-missing-function`（默认 false）、`-no-pgo-warn-mismatch`（默认 false）和 `-no-pgo-warn-mismatch-comdat-weak`（默认 true）。本次打开第一个，并将后两个明确设为 false，以记录普通、COMDAT 和弱链接函数的 hash 错配。诊断包含 IR 符号、当前 hash、丢弃计数上限。缺失为 `no profile data available for function`，错配为 `function control flow change detected (hash mismatch)`。 [Clang 诊断开关](https://github.com/llvm/llvm-project/blob/llvmorg-22.1.8/llvm/lib/Transforms/Instrumentation/PGOInstrumentation.cpp#L202-L224) · [查找和诊断方法](https://github.com/llvm/llvm-project/blob/llvmorg-22.1.8/llvm/lib/Transforms/Instrumentation/PGOInstrumentation.cpp#L1407-L1461) · [错误类别原文](https://github.com/llvm/llvm-project/blob/llvmorg-22.1.8/llvm/lib/ProfileData/InstrProf.cpp#L132-L138)

成功匹配的正证据来自 PGO pass 后 IR 中的真实 `function_entry_count`，包括零次调用的记录。小程序验证使用 `-print-after=pgo-instr-use -print-module-scope` 取得这份 IR，与同一 TU 的诊断合并。用 `llvm-profdata show --all-functions --counts` 读取每条记录，计数定义为普通 IR 计数器之和。相同 PGO 名字有多个 CFG hash 时取最大计数和一次，与 LLVM reader 对错配上限的计算一致。用独立的 `llvm-profdata merge --text` 导出逐项交叉核对。静态函数保留完整 `source_filename;` 前缀。重复定义中只要一处观察到错配，主指标计一次，并另列混合结果。缺少正证据、计数矛盾或日志不完整时，工具拒绝生成完整比率。 [版本 22.1.8 的命名规则](https://github.com/llvm/llvm-project/blob/llvmorg-22.1.8/llvm/lib/ProfileData/InstrProf.cpp#L66-L80) · [reader 的计数上限](https://github.com/llvm/llvm-project/blob/llvmorg-22.1.8/llvm/lib/ProfileData/InstrProfReader.cpp#L1372-L1428) · [计数核对](../../tools/bolt/results/task222/pgo-match/profile-counters.txt)

| 用例 | 预期 mismatch_weight | 实测 mismatch_weight | 核对 |
| --- | ---: | ---: | --- |
| a 未改源码 | 0/8003 | 0/8003 | 9 个匹配 |
| b 热函数 | 1000/8003 | 1000/8003 | `hot`，1 次错配 |
| c 冷函数 | 1/8003 | 1/8003 | `cold`，比未改版高约 0.0125 个百分点 |
| d header inline | 2000/8003 | 2000/8003 | 两条 `_Z6sharedi` 诊断只计一次 |
| e 删除函数 | 0/8003 | 0/8003 | `removed` 为 profile-only，1/8003。新增的 `new_function` 为无记录 |
| f ThinLTO | 1000/8003 | 1000/8003 | 分类与 b 相同，ThinLTO 链接和运行返回 0 |
| g 同名 static | 1000/8003 | 1000/8003 | `a/worker.cpp;_ZL4twini` 错配，`b/worker.cpp;_ZL4twini` 匹配 |

七个用例的实测权重与独立计数的预期差均为 0。该办法在所测普通 IR PGO 和默认静态函数前缀下可行。完整 LLVM 测量仍须验证每个成功 TU 的诊断覆盖，并量化 IR 日志量与编译开销。 [脚本用法](../../tools/skills/tizen-llvm-offline-profile/references/pgo-match.md) · [七组 JSON 与预期值](../../tools/bolt/results/task222/pgo-match/fixture-results.json) · [实测命令与退出码](../../tools/bolt/results/task222/pgo-match/commands.json) · [120 项测试原文](../../tools/bolt/results/task222/pgo-match/final-unit-tests.txt)

完整构建可用日志路径清单传入全部 TU，避免超过命令行参数上限。用清单复测热函数用例，输出与逐条传路径的 JSON 逐字节相同。 [清单复测](../../tools/bolt/results/task222/pgo-match/hot-list-replay.json)

## D · 完整构建测量

测量时间 `2026-12-10T05:04:20-08:00`。/home 可用 161,227,599,872 B，完整构建要求 336,578,967,135 B。 MemAvailable 为 22,218,588,160 B（20.69 GiB），按页对齐后的 MemoryMax 为 13,628,653,568 B，对应档位 2/2/1。 未启动 GBS，未进行完整构建权重或开销测量，也未进行热点 TU 的完整构建对照。 先在完整图上测量覆盖率、基线权重、诊断开销和热点负例，再考虑在维护报告中列出比率。 阈值暂不设定，本轮小程序数据不能校准 1% 等阈值。 [df 原文](../../tools/bolt/results/task222/admission/home-df.txt) · [准入回执](../../tools/bolt/results/task222/admission/decision.json)
