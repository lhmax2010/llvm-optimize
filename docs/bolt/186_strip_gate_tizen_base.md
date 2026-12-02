# 186 · tizen_base BOLT strip 门禁与英文诊断

**已上传 Gerrit 364463 PS1，并创建供 Tizen-Base-Toolchain 验证的分支。** `sandbox/lhmax2025/llvm-363570-strip-fix-20261202` 的远端 head 为 `dd0acf2cf1573acc48693967892fa3e50004f580`。`packaging/` 的非 ASCII 扫描从 **3 行、29 个字符** 降到 **0 行、0 个字符**，363570 PS3 加修复后的组合也为零。QB 结果待用户触发后取得。 [Gerrit 364463](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/364463) · [远端分支核对](../../tools/bolt/results/task186/sandbox-remote.tsv) · [扫描原文](../../tools/bolt/results/task186/packaging-ascii-before.json)

## 修复范围

- 独立修复 `041b63f149c0b38aee744d91a6a00adb3507b724`，父提交 `de305f2c4de2721c7aeb5a677cd0ee32c3be505c`，tree `b13d5d219287a4df82a587659bf8a179d0f6aedf`。整个 diff 仅涉及 `packaging/clang-bolt-helper.py` 和 `packaging/llvm.spec`，共 +88/-21。 [完整 diff](../../tools/bolt/results/task186/product.diff) · [提交说明](../../tools/bolt/results/task186/commit-message.txt)
- `mapped_file_range`、`strip_layout` 和 `verify_strip_layout` 三个函数与批次 2 的 `f048dbf831b3ccb3b46ca3bd57c43d517aa7137b` 逐字节一致。仅 BOLT 与 PGO+BOLT 共用同一门禁。在 helper 第 1977 行，`BOLT_STRIP_LAYOUT_PASS` 逐段报告 `identical` 或 `file-offset-moved`。 [helper 第 846 行起](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/364463/1/packaging/clang-bolt-helper.py)
- 推送前，`tizen_base` 仍是 361624 PS7，363570 最新仍为 PS3 `6ab323adf088581eec9e557a69078475ce327f49`。修复 cherry-pick 到 PS3 无冲突，组合 tree `17d0075c89da84a3fda19ff3b9c1907a4bb16196`，helper 与独立修复一致。 [363570 PS3](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363570/3) · [组合提交 diff](../../tools/bolt/results/task186/combination.diff) · [推送前引用](../../tools/bolt/results/task186/pre-push-refs.txt)

## HQ 日志所示布局

HQ 报告的 `BOLT_GATE_FAILED: strip-all changed program headers or LOAD content` 来自旧门禁对文件布局的比较。日志所示 `e_phoff` 及 PT_PHDR、2 MiB 对齐的可执行 PT_LOAD、GNU_EH_FRAME 的 `p_offset` 各减少 2,097,152 字节，加载地址、大小、权限、对齐不变。新门禁分别处理这些变化：

| 日志中的变化 | 新门禁的比较 |
|---|---|
| LOAD0 中的 `e_phoff` | ELF64 头字节 `[32,40)` 包含在归一化的 `[32,48)` 内，后一半为 `e_shoff`。节表描述字段 `[58,64)` 也归一化。入口地址及其余 ELF 头字段仍须一致。 |
| PT_PHDR、可执行 PT_LOAD、GNU_EH_FRAME 的 `p_offset` | 每份文件先独立验证程序头表的位置、大小和 PT_LOAD 覆盖，再按各自 `e_phoff` 定位 56 字节的表项。归一化仅作用于表项中偏移 8 到 15 的 `p_offset`，其余字段必须一致。PT_PHDR 和 GNU_EH_FRAME 随相同 LOAD 保持映射。 |
| LOAD0 与移动 LOAD 的旧摘要变化 | LOAD0 包含 ELF 头，移动的 LOAD 包含程序头表。分别比较各自文件区间的全部加载字节，仅上述已验证的文件定位字段归零。每个 LOAD 仍须在文件内、互不重叠，且偏移和虚拟地址在对齐值下同余。全部分配节的地址、属性及内容仍须一致。 |

这些偏移变化符合允许条件。HQ 提供的旧摘要无法单独证明归一化后其余字节相同，本次用保存的真实 V3 文件验证了这一步。用产品的 LLVM 22.1.8 `llvm-strip --strip-all` 处理后，V3 旧门禁复现同一报错，新门禁通过。V3 的 `e_phoff`、PT_PHDR（索引 0）和可执行 PT_LOAD（索引 7）的偏移从 `0x7a00000` 降至 `0x7800000`，GNU_EH_FRAME（索引 10）从 `0xd3cb3a0` 降至 `0xd1cb3a0`。旧摘要变化也落在 LOAD0 和移动的 LOAD。新门禁确认 36 个分配节一致，13 个程序头中只有上述 3 个文件偏移变化。V1 的旧、新门禁都通过，strip 前后整文件 SHA256 均为 `e08724d81231d8675c51d4908f4ff0e8d233ef3740c878da1c7eda42dd3532f5`。 [命令、SHA256 与逐段结果](../../tools/bolt/results/task186/real-layout.json) · [V3 strip 前](../../tools/bolt/results/task186/V3-before.readelf.txt) · [V3 strip 后](../../tools/bolt/results/task186/V3-after.readelf.txt)

## 字符扫描

扫描覆盖 `packaging/` 整个文本树，包括 spec、helper、源码脚本中的日志、注释及打包元数据。扫描器单列二进制的压缩模型和 profile 输入。基线扫描 9 个文本文件、列出 4 个压缩输入。组合扫描 11 个文本文件、列出 10 个压缩输入。

| 基线位置 | 原文 | 修改后 |
|---|---|---|
| `packaging/clang-bolt-helper.py:1811` | `日志不可用，无法判定原因` | `log unavailable; cause cannot be determined` |
| `packaging/clang-bolt-helper.py:1820` | `估计值，依据本次构建实际文件大小` | `estimate based on actual file sizes of this build` |
| `packaging/llvm.spec:504` | `§0 traps` | `section 0 traps` |

`reason`、`estimate_note` 和诊断条件保持原样。推送前检查 `check_helper_argv.py` 先写 `packaging-ascii.json`，发现非 ASCII 即退出，然后才检查 shell 分词。仓库内对应 refresh 工作流的已版本化技能目录为 `tizen-llvm-offline-profile`，其检查清单与门禁参考已更新。 [基线修复后扫描](../../tools/bolt/results/task186/product/packaging-ascii.json) · [组合扫描](../../tools/bolt/results/task186/combination/packaging-ascii.json) · [技能检查清单](../../tools/skills/tizen-llvm-offline-profile/SKILL.md)

## 验证

| 检查 | 独立修复 | 363570 PS3 加修复 |
|---|---:|---:|
| Python 编译检查 | PASS | PASS |
| helper 既有套件，含 `test_disk_diagnostics` | 393/393 | 393/393 |
| 176 布局夹具 | 9/9 | 9/9 |
| Tizen RPM 4.14.1 spec 展开 | x86_64、aarch64、armv7l 通过 | x86_64、aarch64、armv7l 通过 |
| `check_helper_argv.py` | 8/8 | 8/8 |
| 对外提交说明及新增行 | ASCII、禁用词 0 | ASCII、禁用词 0 |

参数矩阵为 T/D × PGO 请求开关 × BOLT 开关。批次 1 spec 没有 PGO 开关，两个 PGO 请求档都显式检查其不生效。每个开启 BOLT 的组合有 27 条 helper 调用，关闭组合有 0 条。组合的三架构 spec 展开另检查了 MLGO 输入验证调用和 smoke 标记。技能单测 73/73，其中参数检查测试 6/6。 [静态结果原文](../../tools/bolt/results/task186/static.txt) · [独立修复参数矩阵](../../tools/bolt/results/task186/product/result.json) · [组合参数矩阵](../../tools/bolt/results/task186/combination/result.json) · [技能套件](../../tools/bolt/results/task186/skill-suite.txt) · [对外文本门禁](../../tools/bolt/results/task186/outward-text-gate.json)

初次 helper 运行遇到两个测试准备问题：宿主 PATH 缺 CMake，三处 pipeline 使用的历史合成 ELF 没有映射 PT_PHDR。给测试提供保留的 CMake 3.31.2，并将需要通过布局门禁的合成 ELF 补成合法映射。测试的语义与拒绝断言沿用原意，磁盘诊断断言更新为英文。完整重跑后两个套件均通过。 [独立修复测试日志](../../tools/bolt/results/task186/helper-product-r2.txt) · [组合测试日志](../../tools/bolt/results/task186/helper-combination-r2.txt) · [首次运行原文](../../tools/bolt/results/task186/helper-product-first-run.txt) · [测试夹具 diff](../../tools/bolt/results/task186/helper-fixtures.diff)

整体前移 2 MiB 的夹具通过。六个指定反例的拒绝原文如下。另两项非法 PT_PHDR 偏移、分配节偏移也被拒绝。 [独立修复夹具](../../tools/bolt/results/task186/layout-product.txt) · [组合夹具](../../tools/bolt/results/task186/layout-combination.txt)

```text
REJECTED: strip-all changed LOAD 2 content
REJECTED: strip-all changed program header 2 attributes
REJECTED: strip-all changed program header 3 attributes
REJECTED: LOAD segment 2 violates offset/address alignment
REJECTED: LOAD file ranges overlap
REJECTED: strip-all changed the ELF entry address
```

## 上传记录

独立修复通过 `refs/for/tizen_base` 上传，查询结果为 NEW、PS1，revision 与父提交均相符。QB 分支以新建专用的空期望值租约推送，`ls-remote` 核对通过。完整 LLVM 构建和 QB 未运行。 [Gerrit 推送原文](../../tools/bolt/results/task186/gerrit-push.txt) · [Gerrit 查询原文](../../tools/bolt/results/task186/gerrit-lookup.jsonl) · [QB 分支推送原文](../../tools/bolt/results/task186/sandbox-push.txt)

## 英文 Gerrit 评论草稿

```text
Building with the updated MLGO inputs exposed a BOLT packaging failure
when llvm-strip --strip-all moved the 2 MiB-aligned executable LOAD,
the program header table and the unwind header within the file. Their
virtual addresses, sizes and permissions stayed the same.

The strip gate now validates the file-to-memory mapping and checks
that the loaded bytes are preserved after normalizing the validated
file locators. It also checks the entry point and allocated sections.

A saved BOLT output reproduced the failure and passed the new gate.
The BOLT-only control stayed byte-identical after stripping. The
regression fixtures and the three-architecture spec checks passed.

QB result: [pending]
```
