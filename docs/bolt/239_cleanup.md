# 共享 PC 工作区清理

/home 可用空间从 **48,781,291,520 B** 增至 **227,076,886,528 B**（211.48 GiB），净增 **178,295,595,008 B**（166.05 GiB）。删除 97 项，另收窄 14 个旧 LLVM 工作树。正式 Git 对象、引用和基准资产已保留。

## 盘点与执行范围

路径相对 /home/linhao/Toolchain/development/llvm-optimize。盘点用文件系统分配的块计数，不跟随符号链接，不跨设备。硬链接只记一次，父目录的数值已包含子目录。Git 临时 pack 的归属是证据仓库的传输，未逐个反推任务。修改时间来自各项的 mtime。

/home 初始占用为 1,819,027,046,400 B，工作区可读部分占 351,272,284,160 B。粗略相减得到 1,467,754,762,240 B 的余额，包含工作区拒读块、文件系统开销及两次采样之间的变化。未遍历其他目录。拒读项保留在记录中，工作区统计是可读部分的下界。 [总排名前 50](../../tools/bolt/results/task239/inventory-top50.tsv) · [目录前 50](../../tools/bolt/results/task239/inventory-top50-dir.tsv) · [文件前 50](../../tools/bolt/results/task239/inventory-top50-file.tsv) · [盘点拒读项](../../tools/bolt/results/task239/scan-errors.tsv)

证据工作树须干净且提交可在远端历史找到。237 的 6 份本地跟踪原文与远端归档逐字节相同。未核清的日志、草稿和已打开的资料目录保留。Chromium 浅克隆的提交可从已发布候选追溯，固定 G 已单独提取并核对摘要。 [证据工作树审计](../../tools/bolt/results/task239/worktree-audit.tsv) · [Chromium 源码来源](../../tools/bolt/results/task239/chromium-source.txt)

Git 的 count-objects 将计划中的 tmp_pack_* 报告为垃圾。只删除账号所有且无占用的临时文件。LLVM 旧工作树如可安全收窄，只清除 Git 可恢复的源码。回到完整源码检出时可在对应工作树中运行 git sparse-checkout disable。外部关联工作树所在的对象库和本项目其他仓库仍依赖的 alternates 保留。 [Git 临时 pack 核对](../../tools/bolt/results/task239/git-garbage.txt) · [Git 依赖](../../tools/bolt/results/task239/repo-dependencies.tsv)

Base-Dev 20261127.025007 的公开快照和 RBS repodata 都返回 404，保留这套冻结依赖。237 的四个 primary metadata 可访问，RPM 缓存有固定来源和校验值。237 的 sysroot 仍是基准命令使用的路径。 [HTTP 记录](../../tools/bolt/results/task239/public-metadata.tsv)

## 删除计划与实测

每项的盘点字节是占用量。逐项记录含删除前后的 /home 可用空间和读数之差。共享主机的并行操作也会改变 df。独占块估算只计没有其他硬链接的已删除文件和目录，稀疏检出单列实测。

执行开始时 /home 可用 47,602,176,000 B。已完成项逐项 df 差之和为 180,613,316,608 B，删除项的独占块估算为 146,332,700,672 B。 [逐项执行记录](../../tools/bolt/results/task239/removed.tsv)

计划共 114 项，按盘点字节降序。 [机器可读清单](../../tools/bolt/results/task239/deletion-plan.tsv)

| 路径 | 盘点占用 B | 方式 | 状态 | 单项 df 增量 B |
| --- | ---: | --- | --- | ---: |
| archive/task235/local/chromium | 7,320,088,576 | 可恢复目录 | 已删除 | 7,318,347,776 |
| .git/objects/pack/tmp_pack_mq70wX | 5,055,860,736 | Git 临时 pack | 已删除 | 5,054,377,984 |
| .git/objects/pack/tmp_pack_0StXEJ | 5,055,856,640 | Git 临时 pack | 已删除 | 5,055,287,296 |
| .git/objects/pack/tmp_pack_35SqPM | 5,055,856,640 | Git 临时 pack | 已删除 | 5,055,635,456 |
| .git/objects/pack/tmp_pack_5oTssP | 5,055,856,640 | Git 临时 pack | 已删除 | 5,055,410,176 |
| .git/objects/pack/tmp_pack_G210l6 | 5,055,856,640 | Git 临时 pack | 已删除 | 5,055,115,264 |
| .git/objects/pack/tmp_pack_NwjoLz | 5,055,856,640 | Git 临时 pack | 已删除 | 5,055,688,704 |
| .git/objects/pack/tmp_pack_RH8nuf | 5,055,856,640 | Git 临时 pack | 已删除 | 5,055,762,432 |
| .git/objects/pack/tmp_pack_bWU5uK | 5,055,856,640 | Git 临时 pack | 已删除 | 5,055,242,240 |
| .git/objects/pack/tmp_pack_eMx8HT | 5,055,856,640 | Git 临时 pack | 已删除 | 5,055,582,208 |
| .git/objects/pack/tmp_pack_sK4tb8 | 5,055,856,640 | Git 临时 pack | 已删除 | 5,055,385,600 |
| .git/objects/pack/tmp_pack_zSCzjr | 5,055,856,640 | Git 临时 pack | 已删除 | 5,054,197,760 |
| .git/objects/pack/tmp_pack_zSvQOx | 5,055,856,640 | Git 临时 pack | 已删除 | 5,059,059,712 |
| .git/objects/pack/tmp_pack_mcI13D | 4,761,731,072 | Git 临时 pack | 已删除 | 4,761,370,624 |
| .git/objects/pack/tmp_pack_PGVG5L | 4,667,789,312 | Git 临时 pack | 已删除 | 4,667,101,184 |
| .git/objects/pack/tmp_pack_dsNjDe | 4,586,655,744 | Git 临时 pack | 已删除 | 4,586,356,736 |
| .git/objects/pack/tmp_pack_LQuByW | 4,393,455,616 | Git 临时 pack | 已删除 | 4,393,238,528 |
| .git/objects/pack/tmp_pack_XPB10m | 4,393,455,616 | Git 临时 pack | 已删除 | 4,366,913,536 |
| .git/objects/pack/tmp_pack_uMDjLm | 4,392,538,112 | Git 临时 pack | 已删除 | 4,392,525,824 |
| .git/objects/pack/tmp_pack_Nnca5X | 4,217,819,136 | Git 临时 pack | 已删除 | 4,218,363,904 |
| .git/objects/pack/tmp_pack_bk8CZ5 | 4,217,819,136 | Git 临时 pack | 已删除 | 4,217,778,176 |
| .git/objects/pack/tmp_pack_dhttG9 | 4,217,819,136 | Git 临时 pack | 已删除 | 4,217,954,304 |
| .git/objects/pack/tmp_pack_fh3WpZ | 4,217,819,136 | Git 临时 pack | 已删除 | 4,217,974,784 |
| .git/objects/pack/tmp_pack_pDw3gt | 4,217,819,136 | Git 临时 pack | 已删除 | 4,218,134,528 |
| .git/objects/pack/tmp_pack_cxtocB | 3,726,909,440 | Git 临时 pack | 已删除 | 3,726,901,248 |
| .git/objects/pack/tmp_pack_UQX4fk | 3,575,390,208 | Git 临时 pack | 已删除 | 3,577,630,720 |
| .git/objects/pack/tmp_pack_dWyPhS | 3,061,194,752 | Git 临时 pack | 已删除 | 3,062,046,720 |
| archive/task188/report-worktree | 2,851,459,072 | 远端证据副本 | 已删除 | 2,865,885,184 |
| .git/objects/pack/tmp_pack_VpWaLz | 2,798,264,320 | Git 临时 pack | 已删除 | 2,800,766,976 |
| archive/task148/G4/source | 2,613,850,112 | 收窄源码检出 | 已收窄 | 2,481,901,568 |
| archive/task149-run/G4/source | 2,613,841,920 | 收窄源码检出 | 已收窄 | 2,486,124,544 |
| archive/task151/G4/source | 2,613,837,824 | 收窄源码检出 | 已收窄 | 2,500,370,432 |
| archive/task160/run/G4/source | 2,613,837,824 | 收窄源码检出 | 已收窄 | 2,467,651,584 |
| archive/task149-run/resume/G4/source | 2,613,825,536 | 收窄源码检出 | 已收窄 | 2,472,058,880 |
| archive/task133-n-20261118/G1/source | 2,607,493,120 | 收窄源码检出 | 已收窄 | 2,491,371,520 |
| archive/task154/attempt-1/source | 2,607,484,928 | 收窄源码检出 | 已收窄 | 2,441,252,864 |
| archive/task153/standalone/source | 2,607,468,544 | 收窄源码检出 | 已收窄 | 2,477,363,200 |
| archive/task149-run/resume/N2/source | 2,607,460,352 | 收窄源码检出 | 已收窄 | 2,493,923,328 |
| archive/task149-run/N2/source | 2,607,443,968 | 收窄源码检出 | 已收窄 | 2,494,500,864 |
| archive/task148/N2/source | 2,607,431,680 | 收窄源码检出 | 已收窄 | 2,488,516,608 |
| archive/task148/resume/N2/source | 2,607,431,680 | 收窄源码检出 | 已收窄 | 2,482,987,008 |
| archive/task144/source-c2 | 2,266,988,544 | 收窄源码检出 | 已收窄 | 2,168,672,256 |
| archive/task144/source-ps4 | 2,266,947,584 | 收窄源码检出 | 已收窄 | 2,168,987,648 |
| .git/objects/pack/tmp_pack_A1jDh3 | 2,150,637,568 | Git 临时 pack | 已删除 | 2,150,629,376 |
| .git/objects/pack/tmp_pack_uRlDFk | 2,122,981,376 | Git 临时 pack | 已删除 | 2,123,059,200 |
| .git/objects/pack/tmp_pack_ZdYr6S | 2,051,940,352 | Git 临时 pack | 已删除 | 2,052,022,272 |
| .git/objects/pack/tmp_pack_G6NLt4 | 1,655,709,696 | Git 临时 pack | 已删除 | 1,655,721,984 |
| archive/task230/local/packages/artifacts | 1,256,255,488 | 可恢复目录 | 已删除 | 1,257,619,456 |
| .git/objects/pack/tmp_pack_R9U79R | 1,239,162,880 | Git 临时 pack | 已删除 | 1,239,113,728 |
| temp/hq-review-104-20261116/repo/.git/objects/pack/tmp_pack_sBSyWF | 1,172,267,008 | Git 临时 pack | 已删除 | 1,172,115,456 |
| .git/objects/pack/tmp_pack_QZcM33 | 444,997,632 | Git 临时 pack | 已删除 | 444,985,344 |
| archive/task232/local/gbs/root/local/cache | 414,261,248 | 可恢复目录 | 保留 | 0 |
| archive/task237/local/rpms | 400,130,048 | 可恢复目录 | 已删除 | 400,060,416 |
| archive/task230/local/packages/admission-work | 320,581,632 | 可恢复目录 | 已删除 | 320,028,672 |
| archive/task217-v3/report | 157,454,336 | 远端证据副本 | 已删除 | 163,405,824 |
| archive/task214/worktree | 157,040,640 | 远端证据副本 | 已删除 | 163,229,696 |
| .git/objects/pack/tmp_pack_OgINUM | 142,614,528 | Git 临时 pack | 已删除 | 142,589,952 |
| archive/task225/report | 118,128,640 | 远端证据副本 | 已删除 | 124,080,128 |
| archive/task231/report | 61,374,464 | 远端证据副本 | 已删除 | 67,473,408 |
| archive/task236/report | 59,756,544 | 远端证据副本 | 已删除 | 65,945,600 |
| archive/task201/evidence | 58,744,832 | 远端证据副本 | 已删除 | 58,068,992 |
| archive/task200/evidence | 58,691,584 | 远端证据副本 | 已删除 | 58,494,976 |
| archive/task235/report | 58,609,664 | 远端证据副本 | 已删除 | 64,585,728 |
| archive/task192/report-worktree | 58,540,032 | 远端证据副本 | 已删除 | 58,138,624 |
| archive/task198/evidence | 58,384,384 | 远端证据副本 | 已删除 | 58,269,696 |
| archive/task193/report-worktree | 58,257,408 | 远端证据副本 | 已删除 | 58,023,936 |
| archive/task190/report-worktree | 58,056,704 | 远端证据副本 | 已删除 | 57,827,328 |
| .git/objects/pack/tmp_pack_AmftMi | 41,287,680 | Git 临时 pack | 已删除 | 41,189,376 |
| archive/task230/local/packages/build/gbs-root/local/sources | 23,330,816 | 可恢复目录 | 已删除 | 45,056 |
| archive/task230/local/T-B1/gbs-root/local/repos | 18,640,896 | 可恢复目录 | 保留 | 0 |
| archive/task228/local/only-bolt/gbs-root/local/repos | 18,436,096 | 可恢复目录 | 保留 | 0 |
| archive/task234/report | 12,025,856 | 远端证据副本 | 已删除 | 18,329,600 |
| archive/task233/report | 9,355,264 | 远端证据副本 | 已删除 | 15,659,008 |
| archive/task199/report-worktree | 7,483,392 | 远端证据副本 | 已删除 | 7,372,800 |
| archive/task191/report-worktree | 7,397,376 | 远端证据副本 | 已删除 | 7,102,464 |
| archive/task237/local/chromium-T3-1.time.json | 6,225,920 | 临时文件 | 已删除 | 6,332,416 |
| archive/task237/local/chromium-T3-2.time.json | 6,217,728 | 临时文件 | 已删除 | 6,221,824 |
| archive/task237/local/chromium-T3-3.time.json | 6,197,248 | 临时文件 | 已删除 | 6,205,440 |
| archive/task237/local/chromium-G-1.time.json | 5,410,816 | 临时文件 | 已删除 | 5,382,144 |
| archive/task237/local/chromium-G-3.time.json | 5,316,608 | 临时文件 | 已删除 | 5,316,608 |
| archive/task237/local/chromium-G-2.time.json | 5,279,744 | 临时文件 | 已删除 | 5,279,744 |
| archive/task206/report-worktree | 2,019,328 | 远端证据副本 | 已删除 | 7,979,008 |
| archive/task203/evidence | 1,503,232 | 远端证据副本 | 已删除 | 7,524,352 |
| archive/task186/report-worktree | 1,409,024 | 远端证据副本 | 已删除 | 7,680,000 |
| archive/task202/evidence | 1,327,104 | 远端证据副本 | 已删除 | 7,585,792 |
| archive/task204/evidence | 1,310,720 | 远端证据副本 | 已删除 | 7,659,520 |
| archive/task209/report-worktree | 1,265,664 | 远端证据副本 | 已删除 | 7,442,432 |
| archive/task205/report-worktree | 565,248 | 远端证据副本 | 已删除 | 6,881,280 |
| archive/task194/report-worktree | 561,152 | 远端证据副本 | 已删除 | 6,488,064 |
| archive/task195/workflow-worktree | 401,408 | 远端证据副本 | 已删除 | 6,709,248 |
| archive/task211/report-worktree | 278,528 | 远端证据副本 | 已删除 | 6,537,216 |
| archive/task196/report-worktree | 249,856 | 远端证据副本 | 已删除 | 6,569,984 |
| archive/task210/report-worktree | 217,088 | 远端证据副本 | 已删除 | 6,508,544 |
| archive/task212/report-worktree | 122,880 | 远端证据副本 | 已删除 | 6,557,696 |
| archive/task224/report | 86,016 | 远端证据副本 | 已删除 | 6,578,176 |
| archive/task218/report | 77,824 | 远端证据副本 | 已删除 | 6,291,456 |
| archive/task219/report | 69,632 | 远端证据副本 | 已删除 | 6,385,664 |
| archive/task223/report | 69,632 | 远端证据副本 | 已删除 | 7,409,664 |
| archive/task183/report-worktree | 49,152 | 远端证据副本 | 已删除 | 6,049,792 |
| archive/task185/report-worktree | 49,152 | 远端证据副本 | 已删除 | 5,656,576 |
| archive/task207/report-worktree | 28,672 | 远端证据副本 | 已删除 | 6,545,408 |
| archive/task184/report-worktree | 24,576 | 远端证据副本 | 已删除 | 6,696,960 |
| .git/objects/pack/tmp_pack_3eelot | 8,192 | Git 临时 pack | 已删除 | -1,064,960 |
| .git/objects/pack/tmp_pack_5SfYpe | 8,192 | Git 临时 pack | 已删除 | 270,336 |
| .git/objects/pack/tmp_pack_9eFUIK | 8,192 | Git 临时 pack | 已删除 | 1,486,848 |
| .git/objects/pack/tmp_pack_IJyCzp | 8,192 | Git 临时 pack | 已删除 | -1,171,456 |
| .git/objects/pack/tmp_pack_YBG7ud | 8,192 | Git 临时 pack | 已删除 | -352,256 |
| .git/objects/pack/tmp_pack_i3aMXl | 8,192 | Git 临时 pack | 已删除 | -106,496 |
| .git/objects/pack/tmp_pack_qJhOfI | 8,192 | Git 临时 pack | 已删除 | -1,355,776 |
| .git/objects/pack/tmp_pack_4L8JrM | 4,096 | Git 临时 pack | 已删除 | -57,344 |
| .git/objects/pack/tmp_pack_kkNyxb | 4,096 | Git 临时 pack | 已删除 | 4,096 |
| .git/objects/pack/tmp_pack_xSwfr9 | 4,096 | Git 临时 pack | 已删除 | 4,096 |
| archive/task228/local/only-bolt/fixed-repo/base_20261030 | 4,096 | 可恢复目录 | 已删除 | 172,032 |
| archive/task228/local/unoptimized/fixed-repo/base_20261030 | 4,096 | 可恢复目录 | 已删除 | 106,496 |

## 保留清单

- G、G 的 lld、T3/T1/T0、Base-Dev 的 B0/B1/B3 私有运行根、T-B0/T-B1 的成品 RPM 和 T-B3 载荷。历史基准目录 temp/keep-baselines 和 archive/keep-196 整体保留。
- 168 规程的 177 个和 30 个 TU。237 的 40 个 Chromium .ii、参数、选源清单、2,881 个生成头及摘要。保留脚本依赖的 229 和 237 的证据路径。
- T/D 发布 manifest、原始及压缩 profile、训练收据和测试夹具。最新技能同时保存在本报告工作树。
- 232 的 qemu-accel 本地候选和已发布补丁。原工作区的 gbs_llvm.conf 改动保留。

[保留资产的逐项 SHA256](../../tools/bolt/results/task239/kept-before.tsv) · [保留与权限受限候选](../../tools/bolt/results/task239/held.tsv)

## 后续可释放空间

- 六个其他属主的旧 GBS 构建根中，可读部分合计约 12.96 GB。需要由文件属主核对后另行清理。
- 230 和历史基准库的 40 个调试 RPM，共占 17.70 GB。可先迁到 Native Server 并校验。232 的旧回放 ELF 和历史基准库的大型静态开发包也可另行归档。基准运行用的编译器、运行库和成品 RPM 保留。 [调试包清单](../../tools/bolt/results/task239/future-debug-rpms.tsv)
- 已核对 14 个内容重复的正式 Git pack 或索引副本，可通过对象库迁移或同内容合并再腾出约 9.03 GB。当前正式 pack 和索引均保留。llvm 的外部关联工作树需一并确认。仅留新版浅克隆前，须先保管本地独有分支与提交。 [重复对象文件摘要](../../tools/bolt/results/task239/future-duplicate-packs.tsv)
- 暂时访问失败的快照缓存可在有可验证的镜像或确认不再需要该依赖组合后释放。未发表的报告草稿和日志须先归档或推送。

清理前后的 3,153 项资产 SHA256 清单逐行一致，包括 168 的 177/30 个 TU 和 237 的 40 个 TU。 [清理后摘要复核](../../tools/bolt/results/task239/kept-after.tsv)
