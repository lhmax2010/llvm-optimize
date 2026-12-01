# 179-1 · patchelf 上游修复与 Tizen 回移植核对

与 QB 1244197 的 PIE clang 最直接对应的是 `43b75fbc9ffbc1190fee7c8693ad74cb8286cfd4`，首次发布于 **0.19.0**。它取消了 `rewriteSectionsLibrary()` 将 `e_phoff` 强制改回 ELF 头后方的做法，并在程序头表需要迁移时用目标段的虚拟地址更新 `PT_PHDR`。在 Tizen 0.16.1 上，原补丁和仅含 `src/` 的补丁均无法干净应用。 [上游提交](https://github.com/NixOS/patchelf/commit/43b75fbc9ffbc1190fee7c8693ad74cb8286cfd4) · [0.19.0 发行说明](https://github.com/NixOS/patchelf/blob/0.19.0/ChangeLog.md)

## 与 178 复现的对应关系

`clang-22` 是 `ET_DYN` PIE。Tizen 的 `rewriteSections()` 按 `e_type` 调用 `rewriteSectionsLibrary()`（`src/patchelf.cc` 第 1006–1011 行）。该函数第 725 行从旧 `PT_PHDR` 取 `p_vaddr - p_offset = 0x200000`，第 779 行把 `e_phoff` 设为 `0x40`，第 800 行仍将旧地址差加到新偏移上。输出便是 `0x200040`。覆盖新程序头表的首个 `PT_LOAD` 的地址差为零，因此如果把表放在文件偏移 `0x40`，对应虚拟地址就是 `0x40`。 [Tizen 对应上游 0.16.1 源码](https://github.com/NixOS/patchelf/blob/0.16.1/src/patchelf.cc#L714) · [178 两份发布产物复现](../../tools/bolt/results/task178/layout-controls.json)

| 样本 | `e_phoff` | `PT_PHDR.p_vaddr` | 覆盖整张表的 `PT_LOAD` 对应地址 |
| --- | --- | --- | --- |
| QB 1244197 原始 clang | `0x7800000` | `0x7a00000` | `0x7a00000` |
| Tizen 0.16.1 改写后 | `0x40` | `0x200040` | `0x40` |
| 上游 0.19.3 改写后 | `0x7800000` | `0x7a00000` | `0x7a00000` |

0.19.3 实测保留了原表的位置，表从 13 项扩到 14 项，增长后仍完全落在原 `LOAD` 中。按 0.19.0 发布源码的保守计算，实际输入的扩表候选窗口止于 `0x7800380`，在原表位置和此上界之间没有节起点，因此走保留 `e_phoff` 的分支。`43b75fb` 引入这个分支，`052b1f0` 把碰撞检查区间改为从真实 `e_phoff` 开始，`212d328` 补齐乱序节扫描。这个归因来自对现有 ELF 和上游源码的静态比对。实际运行证据来自 178 的 0.19.3，0.19.0 和单提交回移植的运行结果尚未验证。 [0.19.0 对应实现](https://github.com/NixOS/patchelf/blob/0.19.0/src/patchelf.cc#L843) · [0.19.3 现有回执](../../tools/bolt/results/task178/new-patchelf/result.json)

## 相关上游提交

首次发布版本按上游标签的可达性和发布日期核对。改动行数为完整 diff 的新增和删除行，包含测试和文档。应用列为对同一份未修改的 Tizen 检出的 `git apply --check` 退出码，分别检查完整 diff 和仅 `src/` 的 diff。

| 首发 | 提交与标题 | 涉及函数及与本例的关系 | 完整 diff | 检查（完整 / 源码） |
| --- | --- | --- | ---: | --- |
| 0.19.0 | `43b75fb` Allocate PHT & SHT at the end of the *.elf file | `rewriteSectionsLibrary` 保留可扩展的现有程序头表，必要时迁移。另改 `rewriteSectionsExecutable`、`shiftFile`，将 `haveReplacedSection` 改名为 `hasReplacedSection`，新增 `canReplaceSection`。 [提交](https://github.com/NixOS/patchelf/commit/43b75fbc9ffbc1190fee7c8693ad74cb8286cfd4) | +122 / −76 | 1 / 1 |
| 0.19.0 | `052b1f0` Fix collision detection for resized PHTs | `rewriteSectionsLibrary` 按真实 `e_phoff` 检查扩表冲突，适用于本例的非前置程序头表。 [提交](https://github.com/NixOS/patchelf/commit/052b1f0a66d2162b83e4f10c17c14f5f1e98db1b) | +11 / −9 | 1 / 1 |
| 0.19.0 | `212d328` rewriteSectionsLibrary: scan all shdrs for PHT collision | `rewriteSectionsLibrary` 扫描全部节头，处理节头未按偏移排序的情形。 [提交](https://github.com/NixOS/patchelf/commit/212d328e4f94508ddb800f7b194403b7bed3044e) | +2 / −2 | 1 / 1 |
| 0.19.0 | `0e33894` Fix alignment problem when rewriting sections | `rewriteSectionsLibrary` 用相同对齐约束放置文件偏移与虚拟地址。涉及新 `LOAD` 的同余条件，程序头的旧地址差计算保持原样。 [提交](https://github.com/NixOS/patchelf/commit/0e338941fc730c1e7080ca04fc1ee18b9ae2854b) | +3 / −2 | 1 / 1 |
| 0.19.0 | `0a64a88` Set interpreter only when necessary | `setInterpreter` 在解释器字符串相同时跳过重写。本例两个路径不同，会继续重写。 [提交](https://github.com/NixOS/patchelf/commit/0a64a882084de77846b043a8b88756458ff828d7) | +5 / −0 | 0 / 0 |
| 0.19.2 | `f89e9f9` Fix executable LOAD mapping after strip | `rewriteSectionsExecutable` 按覆盖新表的 `LOAD` 计算基址，并修正跨页增长。只用于 `ET_EXEC`。 [提交](https://github.com/NixOS/patchelf/commit/f89e9f9852fc4d873582d0a612ec492a40f1432c) | +82 / −6 | 1 / 1 |
| 0.19.2 | `e21fc60` tests: make strip-gap-rewrite cover the headerBase fix | 修正 `f89e9f9` 的非 PIE 回归样本，整理 `rewriteSectionsExecutable` 的增长计算。 [提交](https://github.com/NixOS/patchelf/commit/e21fc60f81a011b21baf3e65a27b6d4887808fab) | +31 / −39 | 1 / 1 |
| 0.19.3 | `59acc3d` Fix overlapping LOAD mappings when rewriting executable headers | `rewriteSectionsExecutable`、`shiftFile` 以及新增的 `findLoadSegmentByOffset`、`trimLoadSegments`，处理非 PIE 先增大解释器再改 RPATH 时的重叠和 `.dynamic` 权限。 [提交](https://github.com/NixOS/patchelf/commit/59acc3d98b4961cfddf02090d9426ac735603218) | +216 / −78 | 1 / 1 |
| 0.19.3 | `ed1f192` Find the header LOAD by the start of the program header table | `rewriteSectionsExecutable` 用表的起点查 `LOAD`，处理重复重写且 NOTE 拆分导致表增长的情况。只用于 `ET_EXEC`。 [提交](https://github.com/NixOS/patchelf/commit/ed1f1921bb773254820a2c1dfbee224daac698f4) | +90 / −4 | 1 / 1 |

更早的相关改动涉及相邻的布局问题。下表沿用相同核对口径。 [历史标签](https://github.com/NixOS/patchelf/tags) · [0.19.3 汇总发行说明](https://github.com/NixOS/patchelf/blob/0.19.3/ChangeLog.md)

| 首发 | 提交与标题 | 涉及函数与作用 | 完整 diff | 检查（完整 / 源码） |
| --- | --- | --- | ---: | --- |
| 0.17.1 | `8d2cb4f` Fix bug in file shifting that could cause conflicting PT_LOAD segments | `shiftFile` 和 `rewriteSectionsExecutable` 修正段拆分后页边界上发生的重叠。 [提交](https://github.com/NixOS/patchelf/commit/8d2cb4f9ab8d564904c292099a022ffb3cccd52d) | +7 / −5 | 1 / 1 |
| 0.18.0 | `de3e1f5` Add one extra page to avoid overlapping with next page if its rounded down | `rewriteSectionsExecutable` 增加空间以避免页向下取整时的重叠，后来由 `f89e9f9` 的计算替代。 [提交](https://github.com/NixOS/patchelf/commit/de3e1f5e11f533d8678474eb9234ba35efa960d6) | +29 / −2 | 1 / 1 |
| 0.18.0 | `d925e8c` Avoid overlapping program header table with section header table #457 | `rewriteSectionsLibrary` 在表重叠时移动节头表，并可扩展最后一个 `LOAD`。仍将 `e_phoff` 设到文件头。 [提交](https://github.com/NixOS/patchelf/commit/d925e8c91d06a7099cf03b39ec481f5f43107506) | +78 / −10 | 0 / 0 |
| 0.18.0 | `9f1c0af` Set the alignment of the new LOAD segment the same as others | `rewriteSectionsLibrary` 继承段的最大对齐值。`0e33894` 补齐文件偏移侧的对齐。 [提交](https://github.com/NixOS/patchelf/commit/9f1c0af97b947687d3f916e10baa405b11d57584) | +23 / −5 | 1 / 1 |
| 0.18.0 | `65cdee9` Resize segment mapping rewritten sections if needed | `rewriteSectionsExecutable` 扩展覆盖改写区的 `LOAD`。 [提交](https://github.com/NixOS/patchelf/commit/65cdee904431d16668f95d816a495bc35a05a192) | +45 / −1 | 1 / 0 |
| 0.19.0 | `aec02f6` rewriteSectionsExecutable: keep relocated .dynamic writable | `rewriteSectionsExecutable` 保证迁移后的 `.dynamic` 所在映射可写。 [提交](https://github.com/NixOS/patchelf/commit/aec02f67671ed59ea488e1de1205f68a72894b28) | +82 / −8 | 1 / 1 |

另有尚未发布的 PR #669，提交 `f4e20e86d10a0734e6cc5eb2c56656c99c767eeb`，标题 *Fix AT_PHDR on Linux < 5.18 when growing PIE binaries*。它在 `rewriteSectionsLibrary` 中调整新段的文件偏移与虚拟地址以适配旧内核推导 `AT_PHDR` 的方式。178 的故障已能在 ELF 文件里直接观察到 `PT_PHDR` 与 `LOAD` 不符，PR #669 对应的是另一个兼容条件。 [PR #669](https://github.com/NixOS/patchelf/pull/669)

## Tizen 包和回移植核对

- Gerrit `platform/upstream/patchelf` 的 `refs/heads/tizen_base` 存在。`ls-remote` 和本地临时克隆的 HEAD 均为 `c3c65fdd0e57a845cdef3b0c6dc74c5288130aa4`，标题 `Convert shell scripts from bash to dash compatibility`。这也是 178 记录的 QB worker RPM 的 VCS 提交。 [Tizen 项目](https://review.tizen.org/gerrit/admin/repos/platform/upstream/patchelf) · [178 worker 记录](../../tools/bolt/results/task178/qb-patchelf-worker.txt)
- `packaging/patchelf.spec` 第 2–3 行为 `Version: 0.16.1`、`Release: 0`，第 8–9 行为源码 tar 和 `patchelf.manifest`。`%prep` 第 19–21 行只执行 `%setup -q` 并复制 manifest。**已有补丁列表为空**，spec 无 `Patch` 声明或应用命令，仓库无 `.patch` 或 `.diff` 文件。178 的发布 RPM `0.16.1-1.10` 是构建产物的版本与发行号。
- Tizen 的 `src/patchelf.cc` 和 `src/patchelf.h` 与上游 `0.16.1` 的 Git blob 分别完全一致，ID 为 `4e771bd8316305640bcaaa21ebcfb69cd524213a` 和 `c336c511f328086066d6ad9c1bfd15a905f8e47e`。原补丁的主要差异来自上游 0.16.1 之后的重构。

检查方式如下，`$upstream`、`$tizen` 指工作区内的两个独立克隆。仅源码核对在第一个命令的 `--` 之后加 `src/`。

```sh
git -C "$upstream" diff --binary 43b75fb^ 43b75fb -- |
  git -C "$tizen" apply --check -
```

完整补丁涉及 6 个文件、**+122 / −76**。`src/patchelf.cc` **+111 / −64**，`src/patchelf.h` **+2 / −1**，源码合计 **+113 / −65**。完整和源码检查都报 `src/patchelf.cc:823`、`src/patchelf.h:120` 上下文不匹配。完整检查另外报 `tests/grow-file.sh:7` 不匹配，以及 `tests/repeated-updates.sh`、`tests/short-first-segment.sh` 不存在。`052b1f0` 和 `212d328` 的上下文也依赖改造后的 `rewriteSectionsLibrary()`。

因此回移植应围绕 0.16.1 的 `rewriteSectionsLibrary()` 适配 `43b75fb` 的行为，并保留两项后续碰撞检查的语义。上游变更规模见上表，适配后补丁的行数待实际生成后确认。本次只检查补丁和现有产物，临时 Tizen 检出保持干净。
