"""Publish the cleanup plan or final receipts, with retry on concurrent pushes."""
from pathlib import Path
import shutil
import subprocess as sp
import time

from cleanup import evidence, git, local, r, read

plan=read(evidence/"delete-plan.json")
packs=read(evidence/"pack-plan.json")
initial=read(evidence/"df-before.json")
final=read(evidence/"completion.json") if (evidence/"completion.json").is_file() else None
deleted=[]
if (evidence/"deleted.jsonl").is_file():
    import json
    deleted=[json.loads(line) for line in (evidence/"deleted.jsonl").read_text().splitlines()]
packed=read(evidence/"pack-results.json") if (evidence/"pack-results.json").is_file() else []
if final and final["status"]=="PASS":
    headline=(f"清理前 /home 可用 {final['before']:,} B，清理后 {final['after']:,} B，"
              f"净增加 {final['after']-final['before']:,} B。"
              f"{final['asset_count']:,} 项保留资产的 SHA256 前后一致。")
elif final:
    headline=f"清理停止，{final['reason']}。可用空间 {final['after']:,} B。"
elif deleted:
    available=deleted[-1]["after"]
    headline=(f"目录和缓存清理前 /home 可用 {initial['free']:,} B，该阶段结束后可用 "
              f"{available:,} B，增加 {available-initial['free']:,} B。"
              "重复 Git 文件核对仍在运行。")
    if (evidence/"direct-verification.json").is_file():
        proof=read(evidence/"direct-verification.json")
        headline+=f"该阶段结束后复核了 {proof['asset_count']:,} 项保留资产，SHA256 均一致。"
else:
    headline=(f"清理前 /home 可用 {initial['free']:,} B。"
              f"登记 {len(plan)} 项可删内容和 {len(packs)} 对重复 Git 文件。"
              "当前 Chromium 正式基准结束后开始删除。")

text=["# 242 工作区深度清理","",headline,"",
      "## 保护范围","",
      "L3b 基准使用的编译器、加载器、标准库、177/30 个 Tizen TU 和 40 个 Chromium TU 全部受保护。"
      "L4、L5 使用的固定 LLVM 源、构建与 ARM sysroot、23 个 Tizen 训练输入、15 个 E3 Chromium 输入、"
      "新增语料与逐阶段产物均受保护。汇总读取 240、241 的阶段收据和基准数据。"
      "整包对比保留固定 GN 配置、236 的原始 Chromium 日志及候选提交对象。",
      "",
      "同时保留发布的 T/D profile、源清单和收据、技能与测试夹具、维护文档、qemu-accel 补丁和两版 patchelf。"
      "旧 LLVM 主源码检出仍含本地修改。它和已注册证据工作树按 Git 跟踪文件保护。"
      "168 原私有 V0/V1/V2 路径已不存在，相关旧下载缓存单列。"
      " [路径和逐文件保护清单](../../tools/bolt/results/task242/protected-paths.tsv)",
      "",
      "## 清理计划与结果","",
      "删除使用 idle I/O、nice 19，并固定在一个 E 核。每项前核查路径、设备、inode、挂载点和打开的路径。"
      "241 当前轮次的进程按原计划退出，随后清理与测量通过同一文件锁互斥。"
      "重复 pack 和索引先执行仓库 fsck 并核对两份 SHA256，再通过硬链接合并同内容副本。"
      " [完整删除计划](../../tools/bolt/results/task242/delete-plan.json) ·"
      " [重复文件计划](../../tools/bolt/results/task242/pack-plan.json)","",
      f"计划盘点大小 {sum(row['allocated_bytes'] for row in plan):,} B，"
      f"重复文件盘点大小 {sum(row['dest_allocated_bytes'] for row in packs):,} B。"
      "存在硬链接的文件可能低于盘点大小，最终以 df 为准。","",
      "旧对照缓存涉及 Base-Dev 20261127.025007、Base-Dev 20261030.061217、"
      "Toolchain 20261127.122133 和 QB 1232862、1232863、1240309。"
      "当前实验用 Base-Dev 20261214.053025 的私有根和 241 所用 ARM 训练 sysroot 保留。","",
      "| 路径 | 盘点占用 B | 状态 | 当项 df 增量 B |",
      "| --- | ---: | --- | ---: |"]
by_path={row["path"]:row for row in deleted}
for row in plan[:40]:
    observed=by_path.get(row["path"])
    inc=f"{observed['after']-observed['before']:,}" if observed else "待执行"
    state=observed["status"] if observed else "已登记"
    text.append(f"| `{row['path']}` | {row['allocated_bytes']:,} | {state} | {inc} |")
if final or deleted:
    text+=["",f"已删除 {sum(row['status']=='removed' for row in deleted)} 项，"
           f"硬链接合并 {sum(row['status']=='hardlinked' for row in packed)} 项。"]
    links=[f"[{label}](../../tools/bolt/results/task242/{file})"
           for label,file in (("逐项删除记录","deleted.jsonl"),("Git 合并结果","pack-results.json"),
                              ("保留前","preserved-before.json"),("目录清理后","preserved-after-direct.json"),
                              ("全部清理后","preserved-after.json"))
           if (evidence/file).is_file()]
    if links:
        text += [" · ".join(links)]
text+=["","## Chromium 主目标的磁盘准入","",
       "峰值预算为 88 GiB，另加 40 GiB 看门狗空间，合计 137,438,953,472 B。"
       "工作预算含 10 GiB 源码检出、52 GiB 对象与生成文件、17 GiB ThinLTO 与链接暂存、9 GiB 余量。"
       "236 的完整 x86_64 图完成了 40,977 个 .o 步骤，E3 留存的 15 个 Chromium 输入所产对象最大约 1.31 MB。"
       "两项相乘约为 50 GiB，用来估算同一源码主目标的对象空间。",
       "基准阶段结束后按实测可用空间准入。两个变体都使用 symbol_level=0，"
       "构建 chrome_tizen 及其依赖，提取 Ninja 计时后清理各自的 out。"
       " [241 报告](241_parity2.md)",""]
(r/"docs/bolt/242_cleanup.md").write_text("\n".join(text))
for name in ("cleanup.py","publish.py","candidates.tsv","run-cleanup.sh"):
    shutil.copyfile(local/name,evidence/name)
base=[*git,"-C",r,"-c","user.name=Hao Lin","-c","user.email=hao.lin@samsung.com"]
def cmd(*args,check=True):
    return sp.run([str(x) for x in [*base,*args]],check=check,timeout=180)
cmd("add","docs/bolt/242_cleanup.md","tools/bolt/results/task242")
cmd("diff","--cached","--check")
if cmd("diff","--cached","--quiet",check=False).returncode:
    cmd("commit","-m","Record coordinated workspace cleanup")
for delay in (0,10,20):
    time.sleep(delay)
    try:
        cmd("fetch","--no-tags","origin","refs/heads/bolt-v4")
        cmd("rebase","FETCH_HEAD")
        cmd("push","origin","HEAD:refs/heads/bolt-v4")
        revision=sp.check_output([str(x) for x in [*base,"rev-parse","HEAD"]],text=True).strip()
        remote=sp.check_output([str(x) for x in [*base,"ls-remote","--heads","origin","refs/heads/bolt-v4"]],text=True)
        if remote.split()[0]==revision:
            (local/"published.txt").write_text(revision+"\n")
            break
    except (sp.SubprocessError,OSError) as error:
        print(error,flush=True)
else:
    raise SystemExit("Local report retained. Push verification pending.")
