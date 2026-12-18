# 共享 PC 工作区清理

只读盘点已完成。本项目工作区可读部分占 351,272,284,160 B，/home 起始可用 48,781,291,520 B。以下为删除前清单。

## 盘点与执行范围

路径相对 /home/linhao/Toolchain/development/llvm-optimize。盘点用文件系统分配的块计数，不跟随符号链接，不跨设备。硬链接只记一次，父目录的数值已包含子目录。Git 临时 pack 的归属是证据仓库的传输，未逐个反推任务。修改时间来自各项的 mtime。

/home 初始占用为 1,819,027,046,400 B，工作区可读部分占 351,272,284,160 B。工作区之外只取 /home 的文件系统汇总，未遍历其他目录。拒读项保留在记录中，工作区统计是可读部分的下界。 [总排名前 50](../../tools/bolt/results/task239/inventory-top50.tsv) · [目录前 50](../../tools/bolt/results/task239/inventory-top50-dir.tsv) · [文件前 50](../../tools/bolt/results/task239/inventory-top50-file.tsv) · [盘点拒读项](../../tools/bolt/results/task239/scan-errors.tsv)

证据工作树须干净且提交可在远端历史找到。237 的 6 份本地跟踪原文与远端归档逐字节相同。未核清的日志、草稿和已打开的资料目录保留。Chromium 浅克隆的提交可从已发布候选追溯，固定 G 已单独提取并核对摘要。 [证据工作树审计](../../tools/bolt/results/task239/worktree-audit.tsv) · [Chromium 源码来源](../../tools/bolt/results/task239/chromium-source.txt)

Git 的 count-objects 将计划中的 tmp_pack_* 报告为垃圾。只删除账号所有且无占用的临时文件。LLVM 旧工作树如可安全收窄，只清除 Git 可恢复的源码。外部关联工作树所在的对象库和本项目其他仓库仍依赖的 alternates 保留。 [Git 临时 pack 核对](../../tools/bolt/results/task239/git-garbage.txt) · [Git 依赖](../../tools/bolt/results/task239/repo-dependencies.tsv)

Base-Dev 20261127.025007 的公开快照和 RBS repodata 都返回 404，保留这套冻结依赖。237 的四个 primary metadata 可访问，RPM 缓存有固定来源和校验值。237 的 sysroot 仍是基准命令使用的路径。 [HTTP 记录](../../tools/bolt/results/task239/public-metadata.tsv)

## 删除计划与实测

每项的盘点字节是占用量。逐项记录含删除前后的 /home 可用空间和读数之差。共享主机的并行操作也会改变 df。独占块估算只计没有其他硬链接的已删除文件和目录，稀疏检出单列实测。

计划共 100 项，按盘点字节降序。 [机器可读清单](../../tools/bolt/results/task239/deletion-plan.tsv)

| 路径 | 盘点占用 B | 方式 | 状态 | 单项 df 增量 B |
| --- | ---: | --- | --- | ---: |
| archive/task235/local/chromium | 7,320,088,576 | 可恢复目录 | 待执行 | — |
| .git/objects/pack/tmp_pack_mq70wX | 5,055,860,736 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_0StXEJ | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_35SqPM | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_5oTssP | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_G210l6 | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_NwjoLz | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_RH8nuf | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_bWU5uK | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_eMx8HT | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_sK4tb8 | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_zSCzjr | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_zSvQOx | 5,055,856,640 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_mcI13D | 4,761,731,072 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_PGVG5L | 4,667,789,312 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_dsNjDe | 4,586,655,744 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_LQuByW | 4,393,455,616 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_XPB10m | 4,393,455,616 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_uMDjLm | 4,392,538,112 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_Nnca5X | 4,217,819,136 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_bk8CZ5 | 4,217,819,136 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_dhttG9 | 4,217,819,136 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_fh3WpZ | 4,217,819,136 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_pDw3gt | 4,217,819,136 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_cxtocB | 3,726,909,440 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_UQX4fk | 3,575,390,208 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_dWyPhS | 3,061,194,752 | Git 临时 pack | 待执行 | — |
| archive/task188/report-worktree | 2,851,459,072 | 远端证据副本 | 待执行 | — |
| .git/objects/pack/tmp_pack_VpWaLz | 2,798,264,320 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_A1jDh3 | 2,150,637,568 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_uRlDFk | 2,122,981,376 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_ZdYr6S | 2,051,940,352 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_G6NLt4 | 1,655,709,696 | Git 临时 pack | 待执行 | — |
| archive/task230/local/packages/artifacts | 1,256,255,488 | 可恢复目录 | 待执行 | — |
| .git/objects/pack/tmp_pack_R9U79R | 1,239,162,880 | Git 临时 pack | 待执行 | — |
| temp/hq-review-104-20261116/repo/.git/objects/pack/tmp_pack_sBSyWF | 1,172,267,008 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_QZcM33 | 444,997,632 | Git 临时 pack | 待执行 | — |
| archive/task232/local/gbs/root/local/cache | 414,261,248 | 可恢复目录 | 待执行 | — |
| archive/task237/local/rpms | 400,130,048 | 可恢复目录 | 待执行 | — |
| archive/task230/local/packages/admission-work | 320,581,632 | 可恢复目录 | 待执行 | — |
| archive/task217-v3/report | 157,454,336 | 远端证据副本 | 待执行 | — |
| archive/task214/worktree | 157,040,640 | 远端证据副本 | 待执行 | — |
| .git/objects/pack/tmp_pack_OgINUM | 142,614,528 | Git 临时 pack | 待执行 | — |
| archive/task225/report | 118,128,640 | 远端证据副本 | 待执行 | — |
| archive/task231/report | 61,374,464 | 远端证据副本 | 待执行 | — |
| archive/task236/report | 59,756,544 | 远端证据副本 | 待执行 | — |
| archive/task201/evidence | 58,744,832 | 远端证据副本 | 待执行 | — |
| archive/task200/evidence | 58,691,584 | 远端证据副本 | 待执行 | — |
| archive/task235/report | 58,609,664 | 远端证据副本 | 待执行 | — |
| archive/task192/report-worktree | 58,540,032 | 远端证据副本 | 待执行 | — |
| archive/task198/evidence | 58,384,384 | 远端证据副本 | 待执行 | — |
| archive/task193/report-worktree | 58,257,408 | 远端证据副本 | 待执行 | — |
| archive/task190/report-worktree | 58,056,704 | 远端证据副本 | 待执行 | — |
| .git/objects/pack/tmp_pack_AmftMi | 41,287,680 | Git 临时 pack | 待执行 | — |
| archive/task230/local/packages/build/gbs-root/local/sources | 23,330,816 | 可恢复目录 | 待执行 | — |
| archive/task230/local/T-B1/gbs-root/local/repos | 18,640,896 | 可恢复目录 | 待执行 | — |
| archive/task228/local/only-bolt/gbs-root/local/repos | 18,436,096 | 可恢复目录 | 待执行 | — |
| archive/task234/report | 12,025,856 | 远端证据副本 | 待执行 | — |
| archive/task233/report | 9,355,264 | 远端证据副本 | 待执行 | — |
| archive/task199/report-worktree | 7,483,392 | 远端证据副本 | 待执行 | — |
| archive/task191/report-worktree | 7,397,376 | 远端证据副本 | 待执行 | — |
| archive/task237/local/chromium-T3-1.time.json | 6,225,920 | 临时文件 | 待执行 | — |
| archive/task237/local/chromium-T3-2.time.json | 6,217,728 | 临时文件 | 待执行 | — |
| archive/task237/local/chromium-T3-3.time.json | 6,197,248 | 临时文件 | 待执行 | — |
| archive/task237/local/chromium-G-1.time.json | 5,410,816 | 临时文件 | 待执行 | — |
| archive/task237/local/chromium-G-3.time.json | 5,316,608 | 临时文件 | 待执行 | — |
| archive/task237/local/chromium-G-2.time.json | 5,279,744 | 临时文件 | 待执行 | — |
| archive/task206/report-worktree | 2,019,328 | 远端证据副本 | 待执行 | — |
| archive/task203/evidence | 1,503,232 | 远端证据副本 | 待执行 | — |
| archive/task186/report-worktree | 1,409,024 | 远端证据副本 | 待执行 | — |
| archive/task202/evidence | 1,327,104 | 远端证据副本 | 待执行 | — |
| archive/task204/evidence | 1,310,720 | 远端证据副本 | 待执行 | — |
| archive/task209/report-worktree | 1,265,664 | 远端证据副本 | 待执行 | — |
| archive/task205/report-worktree | 565,248 | 远端证据副本 | 待执行 | — |
| archive/task194/report-worktree | 561,152 | 远端证据副本 | 待执行 | — |
| archive/task195/workflow-worktree | 401,408 | 远端证据副本 | 待执行 | — |
| archive/task211/report-worktree | 278,528 | 远端证据副本 | 待执行 | — |
| archive/task196/report-worktree | 249,856 | 远端证据副本 | 待执行 | — |
| archive/task210/report-worktree | 217,088 | 远端证据副本 | 待执行 | — |
| archive/task212/report-worktree | 122,880 | 远端证据副本 | 待执行 | — |
| archive/task224/report | 86,016 | 远端证据副本 | 待执行 | — |
| archive/task218/report | 77,824 | 远端证据副本 | 待执行 | — |
| archive/task219/report | 69,632 | 远端证据副本 | 待执行 | — |
| archive/task223/report | 69,632 | 远端证据副本 | 待执行 | — |
| archive/task183/report-worktree | 49,152 | 远端证据副本 | 待执行 | — |
| archive/task185/report-worktree | 49,152 | 远端证据副本 | 待执行 | — |
| archive/task207/report-worktree | 28,672 | 远端证据副本 | 待执行 | — |
| archive/task184/report-worktree | 24,576 | 远端证据副本 | 待执行 | — |
| .git/objects/pack/tmp_pack_3eelot | 8,192 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_5SfYpe | 8,192 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_9eFUIK | 8,192 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_IJyCzp | 8,192 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_YBG7ud | 8,192 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_i3aMXl | 8,192 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_qJhOfI | 8,192 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_4L8JrM | 4,096 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_kkNyxb | 4,096 | Git 临时 pack | 待执行 | — |
| .git/objects/pack/tmp_pack_xSwfr9 | 4,096 | Git 临时 pack | 待执行 | — |
| archive/task228/local/only-bolt/fixed-repo/base_20261030 | 4,096 | 可恢复目录 | 待执行 | — |
| archive/task228/local/unoptimized/fixed-repo/base_20261030 | 4,096 | 可恢复目录 | 待执行 | — |

## 保留清单

- G、G 的 lld、T3/T1/T0、Base-Dev 的 B0/B1/B3 私有运行根、T-B0/T-B1 的成品 RPM 和 T-B3 载荷。历史基准目录 temp/keep-baselines 和 archive/keep-196 整体保留。
- 168 规程的 177 个和 30 个 TU。237 的 40 个 Chromium .ii、参数、选源清单、2,881 个生成头及摘要。保留脚本依赖的 229 和 237 的证据路径。
- T/D 发布 manifest、原始及压缩 profile、训练收据和测试夹具。最新技能同时保存在本报告工作树。
- 232 的 qemu-accel 本地候选和已发布补丁。原工作区的 gbs_llvm.conf 改动保留。

[保留资产的逐项 SHA256](../../tools/bolt/results/task239/kept-before.tsv) · [保留与权限受限候选](../../tools/bolt/results/task239/held.tsv)

## 后续可释放空间

- 旧 GBS 构建根的其他属主残留只列清单。需要其属主确认并清理。
- 230 的调试 RPM 和 232 的旧回放 ELF 可先迁到 Native Server，校验摘要后去掉本地副本。基准运行用的编译器、运行库和成品 RPM 继续保留。
- 依赖旧 alternates 的大对象库可在相关仓库迁移并独立校验后整理。llvm 的外部关联工作树需一并确认。仅留新版浅克隆前，须先保管本地独有分支与提交。
- 暂时访问失败的快照缓存可在有可验证的镜像或确认不再需要该依赖组合后释放。未发表的报告草稿和日志须先归档或推送。
