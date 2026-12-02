# tizen_base 上 LLVM 的当前基线核对

**结论 A。** 截至 2026-12-01，Gerrit 上 `platform/upstream/llvm` 的 `tizen_base` 分支头就是 361624 PS7 的 `de305f2c4de2721c7aeb5a677cd0ee32c3be505c`。PS7 之后新增 **0 个提交**，产品 tree、spec 和构建参数均无差异。批次 2 候选的 19 个提交已在独立稀疏工作树逐个重放，**无冲突，结果 tree 与原候选一致**。182 可以照常推进，T profile 无需因本次基线核对重新生成。下一次 Tizen-Base-Toolchain QB 固定使用 **`tizen-base-toolchain_20261127.122133`**。 [361624 PS7](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/361624/7) · [推荐快照 manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/manifest/tizen-base-toolchain_20261127.122133_standard.xml)

## 分支头与公开快照

| 来源 | LLVM 提交 | 证据 |
| --- | --- | --- |
| Gerrit `refs/heads/tizen_base` | `de305f2c4de2721c7aeb5a677cd0ee32c3be505c` | 两次 `git ls-remote` 均与 `refs/changes/24/361624/7` 完全相同。 |
| Gerrit `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` | `f048dbf831b3ccb3b46ca3bd57c43d517aa7137b` | 同次 `git ls-remote` 的候选分支头。 |
| 快照 `20261127.122133` | `de305f2c4de2721c7aeb5a677cd0ee32c3be505c` | [manifest 第 113 行](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/manifest/tizen-base-toolchain_20261127.122133_standard.xml) |
| 公开 `latest`，实际 ID `20261201.012629` | `3bf2e511e562a4b434ebe0cfffc84fb694c897f5` | [build.xml](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/latest/build.xml) · [manifest 第 113 行](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/latest/builddata/manifest/tizen-base-toolchain_20261201.012629_standard.xml) · [363353 PS2](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/363353/2) |

`git merge-base --is-ancestor de305f2c current-base` 返回 0。分支头与 PS7 的完整提交 ID 相同，两侧 tree 均为 `f10c60b808225b98464ab0109fc8e945da7fcb8c`。公开 `latest` 使用 363353 PS2 的 LLVM，和当前 `tizen_base` 是不同的来源。 [183 号的两份发布核对](183_lld_downstream_fixes.md)

## PS7 至当前头的提交与完整差异

`git log de305f2c..current-base` 结果为空，`git rev-list --count` 为 0，因而该范围没有作者、标题、Gerrit 号或日期可列。当前头本身是 **Dongkyun Son** 的 *packaging: split tool subpackages into a standalone llvm-tools-subpkgs spec*，Gerrit 361624 PS7，作者日期为 2026-11-13 22:25:55 PST，Gerrit 合入时间为 2026-11-26 04:17:34 PST。 [Gerrit 361624](https://review.tizen.org/gerrit/c/platform/upstream/llvm/+/361624)

| 核对 | 结果 |
| --- | --- |
| 全 tree diffstat，`git diff --stat de305f2c current-base` | 空输出，0 字节，0 文件 |
| 所有 spec 的完整 diff，`git diff --full-index de305f2c current-base -- ':(glob)**/*.spec'` | 空输出，0 字节。其中包括 `packaging/llvm.spec` 和 `packaging/llvm-tools-subpkgs.spec`。 |
| (i) clang/LLVM 源码 | 无差异 |
| (ii) clang 编译参数或 CMake 配置 | 无差异 |
| (iii) 批次 2 涉及的 spec 段落、helper、Source 编号 | 无差异 |
| (iv) 版本号、其他打包或其他文件 | 无差异 |

## 批次 2 候选的本地变基

- 原候选为 `f048dbf831b3ccb3b46ca3bd57c43d517aa7137b`，它与当前分支头的 merge base 为 `de305f2c4de2721c7aeb5a677cd0ee32c3be505c`。
- 普通 `git rebase current-base` 原文为 `HEAD is up to date.`，HEAD 保持原候选。
- 在独立稀疏工作树强制重放以验证每个提交，命令为 `git rebase --force-rebase --reapply-cherry-picks --onto current-base de305f2c`。19/19 完成，退出码 0，冲突文件 0，`git ls-files -u` 输出为空。
- 本地重放 HEAD 为 `77c68015c55a31c328c89ec35ccc8806f65b31ae`。其 tree 与原候选相同，均为 `43406e22919c79c78aaa4f45e1d3ca243f73da40`，两者 `git diff --exit-code` 返回 0。该重放用于核对，后续仍可使用原候选标识。

## 下一次 QB 的基线

Tizen-Base-Toolchain QB 固定到 **`tizen-base-toolchain_20261127.122133`**。该快照同时满足 LLVM 等于当前 `tizen_base` 和四个下游修复已纳入两个条件。逐项比对 manifest 与四个仓库当前 `refs/heads/tizen_base`，提交完全相同。公开 `latest` 也包含这四个修复，其 LLVM revision 为另一条提交链。 [推荐快照 manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261127.122133/builddata/manifest/tizen-base-toolchain_20261127.122133_standard.xml) · [公开 latest manifest](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Toolchain/latest/builddata/manifest/tizen-base-toolchain_20261201.012629_standard.xml)

| 包 | 已合入变更 | 两个快照 manifest 的提交 |
| --- | --- | --- |
| libtirpc | [361320](https://review.tizen.org/gerrit/c/platform/upstream/libtirpc/+/361320) | L102 `5d861c14acf85d4e329a83f1f962b84818bc35ad` |
| elfutils | [361323](https://review.tizen.org/gerrit/c/platform/upstream/elfutils/+/361323) | L49 `0c7a6942cca404d1a35a3f94f3fe00de589fa5c2` |
| zlib | [361329](https://review.tizen.org/gerrit/c/platform/upstream/zlib/+/361329) | L242 `219215ee07b73248974208b8c4c3f79a7af20ac6` |
| ncurses | [361325](https://review.tizen.org/gerrit/c/platform/upstream/ncurses/+/361325) | L121 `2423b921796e13a54e57ddd99b618d908cb9ff01` |

核对使用独立的候选和报告稀疏工作树，任务目录占用约 21 MiB。没有启动构建或操作 182 的编排单元。
