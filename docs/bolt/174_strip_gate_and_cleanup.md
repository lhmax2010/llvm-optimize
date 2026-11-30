# 174/175 · BOLT strip 门禁与工作区清理

V3 重现 QB 1242771 失败，strip 后文件与 QB 失败候选的 SHA256 相同。实际变化是一个 LOAD 前移 2 MiB 和关联文件偏移的重写，可分配节数据相同。V1 重复 strip 字节不变。GBS 的 NOPASSWD 规则仍在。清理仅在 W 和 B 执行，无构建或提权。

## A · BOLT strip 门禁

**V3 复现失败，且 strip 后的 SHA256 与 QB 1242771 的失败候选逐字相同。** V1 已是发布版 strip 后产物，再 strip 一次后整文件不变，通过布局门禁。V1 缺少预 strip 所要求的 `.note.bolt_info`，本次没有重建仅 BOLT 的预 strip 输入。

原日志实际到第 24728 行结束。附件从第 24677 行起，包含第 24717 行之前 40 行和之后直到 EOF 的全部 11 行，保留原字节。 [QB 错误窗口原文](../../tools/bolt/results/task174/qb-1242771-lines-24677-24757.txt)

候选 a752ddf8 的 `packaging/clang-bolt-helper.py` 第 2217–2218 行先调用 strip 再比布局。第 2289–2306 行复制 BOLT 输出，执行 `call([str(tool), '--strip-all', str(after)], Path(result).with_suffix('.strip.log'), timeout=600)`，完成前后身份审计。实际产品 argv 为 `build/bin/llvm-strip --strip-all BUILD/llvm-22.1.8/build/clang-bolt/clang.candidate`，工具和候选路径在构建根内为绝对路径。第 1154–1184 行比较整个 ELF64 头、13 个 program header 字段及每一段 LOAD 文件范围的 SHA256。哈希只把 e_shoff、e_shnum、e_shstrndx 三处字段置零；任一比较不同即拒绝。 [逐行源代码](../../tools/bolt/results/task174/product-strip-source.txt)

本地从保留的 G4 LLVM RPM 取同版本工具，按原参数 `--strip-all` 操作两个新副本，再调用原版 Python 布局门禁。工具经私有动态加载器启动，记录实际 argv。工具 SHA256 为 `a6850cf77a807b642cb8e6b25c647542dcd27e518c63079ac494e259a5ad5eca`，QB 使用 `722d80ef5cf3201d5a91e642fb8b5038998228a2dea45d1e77d952df6ea099f9`。V3 预 strip SHA256 `6213d40a9124f3b696933efedd89c739072d24d4fd69f8a7ce22f20893006f00` 与 QB 的预 strip 文件不同；两边最终候选同为 `ab6db137233cb3357cabd41d396fcefba76320b36f378fd098ea15fab59eade0`。本地没有 QB worker 的预 strip ELF 或工具原件。 [工具和结果](../../tools/bolt/results/task174/strip-probe.json)

| 二进制 | strip 后结果 | PHDR 或 LOAD 字节差别 |
|---|---|---|
| V3，G7 的 PGO+BOLT | FAIL，复现 | PHDR、可执行 LOAD[7]、GNU_EH_FRAME 的文件偏移统一减 `0x200000`。虚拟地址、大小、权限、对齐和入口不变。 |
| V1，QB 1232863 已 strip 成品 | PASS | 前后 SHA256 同为 `e08724d81231d8675c51d4908f4ff0e8d233ef3740c878da1c7eda42dd3532f5`，五个 LOAD 哈希、节和 program header 均不变。 |

### V3 字节定位

- 首个 LOAD[2] 的 ELF 头共有七个字节改变。偏移 `0x22` 为 `a0 → 80`，对应 e_phoff 从 `0x7a00000` 变成 `0x7800000`。其余六个字节属于门禁本来就归零的 e_shoff、e_shnum、e_shstrndx。
- LOAD[7] 的文件偏移由 `0x7a00000` 变成 `0x7800000`，虚拟地址仍为 `0x7a00000`。按虚拟地址对齐，段内只有三个字节不同。段相对 `0x0a`、`0x192` 为 `a0 → 80`，分别属于 PHDR、LOAD[7] 的 p_offset；相对 `0x23a` 为 `3c → 1c`，属于 GNU_EH_FRAME 的 p_offset。其余三个 LOAD 的原始 SHA256 相同。
- 36 个 SHF_ALLOC 节的数据哈希全部相同，NOBITS 节没有文件数据。LOAD[7] 内的 `.text`、`.text.cold`、`.eh_frame`、`.gcc_except_table`、`.rodata`、`.rodata.cold`、`.eh_frame_hdr` 只改文件偏移。删除的 `.comment`、`.GCC.command.line`、`.symtab`、`.strtab`、`.note.bolt_info` 均在 LOAD 之外。`.shstrtab` 重写。
- G7 的实际重写日志显示 BOLT 在 `0x7a00000` 新建 program header table，并报告 `--use-old-text` 需要 81,490,190 B、原区域只有 80,773,998 B（2 MiB 对齐）。重写结果把代码放到新的 LOAD。strip 再压紧文件布局，引发当前门禁对文件偏移的拒绝。实测没有可执行指令或其他可分配节字节变化，也没有发现在 LOAD 中删去非分配节。

[V3 ELF 头前](../../tools/bolt/results/task174/V3-before-program.txt) · [后](../../tools/bolt/results/task174/V3-after-program.txt) · [节前](../../tools/bolt/results/task174/V3-before-sections.txt) · [节后](../../tools/bolt/results/task174/V3-after-sections.txt) · [逐段 SHA256 和逐字节范围](../../tools/bolt/results/task174/V3-comparison.json) · [BOLT 重写原文](../../tools/bolt/results/task174/V3-rewrite.txt)

[V1 ELF 头前](../../tools/bolt/results/task174/V1-before-program.txt) · [后](../../tools/bolt/results/task174/V1-after-program.txt) · [节前](../../tools/bolt/results/task174/V1-before-sections.txt) · [节后](../../tools/bolt/results/task174/V1-after-sections.txt) · [逐段 SHA256](../../tools/bolt/results/task174/V1-comparison.json)

### 可选修复

| 方案 | clang 与批次 1 的影响 | 验证 |
|---|---|---|
| PGO 路径增加严格的“整段文件重排”判定 | 保留当前 strip 产物。仅接受相同映射、对齐、尺寸和权限，且 PHDR、GNU_EH_FRAME 等文件偏移同步，按 VA 对齐后除已验证的结构偏移字段外逐字节相同。仅 BOLT 走现有门禁。 | V3 正例，另在副本上改变指令、权限、RELRO、关联偏移分别验证拒绝。QB 复核实际 worker、debuglink/post 及 T/D 打包。 |
| 保留严格门禁，使用或实现保留文件偏移的 strip 路径 | 保持原映射和指令，文件可能多留约 2 MiB 布局间隙。若只在 PGO 路径启用，批次 1 无差异；当前没有证据表明常用 strip 参数能单独做到。 | V3 上使用现有门禁验证，确认无符号表和 BOLT note，运行原真实输入检查。QB 复核工具来源、大小门禁、debuglink 和打包。 |

两条都是方案，本轮未修改产品代码。第一条有现成的 V3 正例，优先验证其拒绝边界。

## B · GBS 权限

`sudo -n -l` 返回 0，匹配现有的 `NOPASSWD: /usr/bin/build`，并列出 scratch mount/umount、mkdir、复制配置、chroot、日志移动、RPM 硬链接等配套命令。没有执行任何提权命令。 [规则原文](../../tools/bolt/results/task174/sudo-list.txt)

149-run N2 通过用户服务调用 `gbs build`，用正常初始化及 `_without_llvm_speedup 1`，日志进入 `init_buildsystem`。154-B 也由用户服务调用 GBS 正常初始化，构建返回 0。两者的后端是 /usr/bin/build 的 chroot 模式，用户服务本身不替代其权限。172 的实测是 depanneur 调用 `sudo /usr/bin/build`，本机独立 `unshare` 拒绝 UID 映射，单 UID 的 bwrap 无法切换到 abuild 399。该轮禁止提权，也低于磁盘准入，未启动 G4。没有观察到 sudoers 拒绝 GBS 的构建失败。

恢复的最小条件是磁盘通过准入并在未来任务明确允许 82 入口使用现有 GBS NOPASSWD 调用。按本次规则列表，无须恢复或扩大 sudoers。若继续禁止宿主提权，需要另行验证能映射 chroot root 与 abuild 用户、且产物与原入口可比的构建环境。 [历史调用、日志与探测](../../tools/bolt/results/task174/gbs-comparison.json)

## C · 磁盘清理

df 起点和终点使用 /home 同一文件系统，期间有并发磁盘变化。逐层差值与基于删除项估算的释放量分别报告。

~~~text
Filesystem         1B-blocks          Used   Available Use% Mounted on
/dev/sda1      1967844950016 1768684609536 99123728384  95% /home
Filesystem         1B-blocks          Used    Available Use% Mounted on
/dev/sda1      1967844950016 1756362498048 111445839872  95% /home
~~~

| 层 | 文件系统起始可用 B | 结束可用 B | 差值 B |
|---|---:|---:|---:|
| 1 | 96,154,112,000 | 99,444,822,016 | 3,290,710,016 |
| 2 | 99,444,809,728 | 108,435,800,064 | 8,990,990,336 |
| 3 | 108,435,775,488 | 108,435,767,296 | -8,192 |
| 4 | 108,435,750,912 | 108,435,750,912 | 0 |
| 3 硬链接补核 | 108,434,944,000 | 111,445,856,256 | 3,010,912,256 |

第 1 层构建残留已确认删除的已分配空间估计 3,380,834,304 B。另删除 2 个核实私有副本的 T 项目 clang 下载包，共 135,062,206 B。第 2 层完成 3 个验证后归档删除，另释放旧 B1 ELF 副本 16 个、5,905,396,768 B。B1 RPM 保留。第 3 层删除 23 个逐个核对 SHA256 的本机 G4 RPM，名义大小 2,597,404,474 B。第 4 层 SKIPPED，not every local branch tip is verified as pushed under its branch ref。

库目录内的 23 个文件原有两个硬链接，首次删名后磁盘块仍在。随后逐项用设备、inode 和 SHA256 核实 G4 构建根内的对应文件名，已删 23 项，其最后一条硬链接分配块合计 2,597,466,112 B。第 4 层在两次第 3 层测量之间只读核对分支，未执行 GC。 [硬链接补核原文](../../tools/bolt/results/task174/C-layer3-aliases.json)

第 1 层只处理 T 的两个已记录 clang 下载包，先核对 RPM SHA256，再重读包内 clang-22 并与私有根核对。未匹配的项目或包保留。Base-Dev 包为 D 预留。

盘点 du 状态码 124。超时或权限返回时，只把可见数据作为下界。a 为新批次输入，b 为已结束可尝试无损归档，c 为确认可复建的中间物，d 为无法证明可释放。a、d 保留。

本轮按 30 分钟预算结束时还有子树未遍历。下表只排序已测项目。最近一轮全量盘点的独立参考与分类保存在 [盘点 JSON](../../tools/bolt/results/task174/C-top30.json)，历史数字不代报本轮大小。

| 目录 | 字节 | 类 | 依据 |
|---|---:|---|---|
| `/home/linhao/Toolchain/development/llvm-optimize/temp/keep-baselines` | 31,051,993,088 | a | retained input, repository/history, or container of retained paths |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/runpath-fix-20261026` | 18,177,810,432 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261013` | 17,341,120,512 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/arm-archive-stage1-c-newrepo-20261010` | 9,917,100,032 | b | explicit historical directory; requires a verified lossless archive |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/bench_results` | 7,820,951,552 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/hq-review-104-20261116` | 7,658,729,472 | a | retained input, repository/history, or container of retained paths |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-on-hybrid-20261024` | 7,275,413,504 | a | retained input, repository/history, or container of retained paths |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/hq-463c9a13` | 7,249,158,144 | b | explicit historical directory; requires a verified lossless archive |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/arm-source-root-probes-20261010` | 6,914,539,520 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/hybrid-sandbox-20261019` | 6,080,749,568 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/pgo-bolt-followup-20261105` | 6,040,977,408 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/hybrid-link-20261015` | 5,731,500,032 | b | explicit historical directory; requires a verified lossless archive |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/qb-meta-switch-20261028` | 4,820,525,056 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/debuglink-tb20261026` | 4,800,630,784 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-measurement-20260918` | 3,940,847,616 | b | explicit historical directory; requires a verified lossless archive |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/toolchain-baseline` | 3,049,902,080 | a | retained input, repository/history, or container of retained paths |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/review-20261102` | 2,823,204,864 | b | explicit historical directory; requires a verified lossless archive |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/hq-review-105-20261116` | 2,120,474,624 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/release-contract-v2-20261013` | 1,060,077,568 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/release-debug-independence-20261013` | 943,308,800 | b | explicit historical directory; requires a verified lossless archive |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/qb-1225393-1225395` | 756,129,792 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/review-r11-101-exports` | 711,364,608 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/qb-20261102` | 622,141,440 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/arm-source-review-round1-20261010` | 587,771,904 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261015-validation` | 487,247,872 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-final-20260918` | 472,113,152 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/archive-fix-20260923` | 432,791,552 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-v4-20261023-cache-release-fix` | 355,614,720 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/hardening-ps4-20261114` | 340,254,720 | d | equivalence, usage or Git/evidence retention not proven |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-holdout-20260920` | 305,201,152 | d | equivalence, usage or Git/evidence retention not proven |

### 历史目录归档结果

| 原目录 | 结果 | 归档或保留依据 |
|---|---|---|
| `/home/linhao/Toolchain/development/llvm-optimize/temp/arm-archive-stage1-c-newrepo-20261010` | RETAINED | Dependent Git alternate: /home/linhao/Toolchain/development/llvm-optimize/temp/arm-archive-stage1-c-newrepo-20261010/c1-export-repository/.git/objects |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/hq-463c9a13` | RETAINED | Multiple Git worktrees: /home/linhao/Toolchain/development/llvm-optimize/temp/hq-463c9a13/repo |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/hybrid-link-20261015` | RETAINED | Dependent Git alternate: /home/linhao/Toolchain/development/llvm-optimize/temp/hybrid-link-20261015/source/.git/objects |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/bolt-measurement-20260918` | ARCHIVED_AND_DELETED | 363 个文件，3,943,400,897 B，经解压逐文件核对，XZ SHA256 `e845ef0fa2c98a63dbe113afeb11b90d227bdf94dba0ecc15eb38e088dc499e4` |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/review-20261102` | RETAINED | Dependent Git alternate: /home/linhao/Toolchain/development/llvm-optimize/temp/review-20261102/source/.git/objects |
| `/home/linhao/Toolchain/development/llvm-optimize/temp/release-debug-independence-20261013` | ARCHIVED_AND_DELETED | 1114 个文件，940,389,603 B，经解压逐文件核对，XZ SHA256 `157da88efe7befe5af1bbdd48b5e7848ff3568de31d3dce74adc860c8de3e3d8` |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task142` | RETAINED | Parent prohibits removal: /home/linhao/Toolchain/development/llvm-optimize/archive/task142/V1-a1/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0 |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task146` | ARCHIVED_AND_DELETED | 52 个文件，1,920,845,016 B，经解压逐文件核对，XZ SHA256 `4c4d1213d37091582be9e14241777d2f9082dd8bf6b1e5111adfeedfc557f0ca` |

[保留 Git 目录的 alternate 与工作树关系](../../tools/bolt/results/task174/C-history-git-dependencies.json)

### 仅用户运行的残留清理

脚本及其固定摘要清单均未执行。可读取且符合清理条件的 root 文件估计 2,063,450,112 B。权限屏蔽的内容不计入估算。

| 路径 | 属主 UID | 估计可释放 B | 依据 |
|---|---:|---:|---|
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task148/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 12,288 | finished or interrupted stage; recorded outputs and evidence retained |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task148/N2/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 12,288 | finished or interrupted stage; recorded outputs and evidence retained |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task149-run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 0 | finished or interrupted stage; recorded outputs and evidence retained |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task150/preview-1/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 0 | finished or interrupted stage; recorded outputs and evidence retained |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task150/preview-2/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 0 | finished or interrupted stage; recorded outputs and evidence retained |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task151/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 1,031,704,576 | finished or interrupted stage; recorded outputs and evidence retained |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task148/resume/N2/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 12,288 | finished or interrupted stage; recorded outputs and evidence retained |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task149-run/resume/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 0 | finished or interrupted stage; recorded outputs and evidence retained |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task149-run/resume/N2/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 0 | finished or interrupted stage; recorded outputs and evidence retained |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task160/run/G4/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 1,031,696,384 | finished or interrupted stage; recorded outputs and evidence retained |
| `/home/linhao/Toolchain/development/llvm-optimize/archive/task142/V1-a1/gbs-root/local/BUILD-ROOTS/scratch.x86_64.0` | 0 | 12,288 | Layer 2 found a root-owned scratch residue from completed historical V1 attempt. Keep its logs and evidence. |

~~~sh
sudo /usr/bin/python3 /home/linhao/Toolchain/development/llvm-optimize/archive/task174/sudo-clean.py
~~~

[完整脚本](../../tools/bolt/results/task174/sudo-clean.py) · [精确清单](../../tools/bolt/results/task174/C-sudo-manifest.json)

A 的候选 ELF 和工具留在本机，以下为身份记录。

- `/home/linhao/Toolchain/development/llvm-optimize/archive/task174/V3/clang.candidate` · 221,427,272 B · `ab6db137233cb3357cabd41d396fcefba76320b36f378fd098ea15fab59eade0`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task174/V1/clang.candidate` · 152,532,400 B · `e08724d81231d8675c51d4908f4ff0e8d233ef3740c878da1c7eda42dd3532f5`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task174/tools/g4/llvm-strip` · 195,144 B · `a6850cf77a807b642cb8e6b25c647542dcd27e518c63079ac494e259a5ad5eca`
- `/home/linhao/Toolchain/development/llvm-optimize/archive/task174/tools/g4/libxml2.so.16` · 1,318,816 B · `c58d2d00e070e26bb4d7a65236dade04576ef7313169335312fb80535ffcb0a6`

[第 1 层原始记录](../../tools/bolt/results/task174/C-layer1.json) · [第 2 层原始记录](../../tools/bolt/results/task174/C-layer2.json) · [第 3 层原始记录](../../tools/bolt/results/task174/C-layer3.json) · [第 4 层原始记录](../../tools/bolt/results/task174/C-layer4.json)
[du 原文](../../tools/bolt/results/task174/inventory.tsv) · [保留引用和语料核对](../../tools/bolt/results/task174/C-retention.json)
