"""Render the cleanup receipt and publish only its report and evidence."""
import shlex
import shutil
import subprocess as sp
import time

from clean import a, base, e, free, git, load, local, r, w

status=load(e/"initial.json")
plans=[(p.name,load(p)) for p in (e/"scratch-plan.json",e/"repository-plan.json",e/"repository-followon-plan.json",
       e/"repository-provider-plan.json",e/"cache-plan.json",e/"materialization-plan.json") if p.exists()]
records=[__import__("json").loads(line) for line in (e/"deleted.jsonl").read_text().splitlines()] if (e/"deleted.jsonl").exists() else []
roots=load(e/"root-residuals.json") if (e/"root-residuals.json").is_file() else []
complete=load(e/"completion.json") if (e/"completion.json").exists() else None
after=complete["free"] if complete else free()
gate=137438953472
gib=1024**3
mem=int(next(line.split()[1] for line in __import__("pathlib").Path("/proc/meminfo").read_text().splitlines()
             if line.startswith("MemAvailable:")))*1024
memory_cap=max(0,min(mem-8*gib,20*gib))
text=["# 245 Chromium 准入磁盘清理",""]
if complete:
    text+=[f"/home 可用空间从 {status['free']:,} B 增至 {after:,} B，净释放 {after-status['free']:,} B。"
           f"{complete['verified']:,} 项保留资产及固定 Chromium 提交的 SHA256 复核一致。"]
else:
    text+=[f"清理前 /home 可用 {status['free']:,} B。当前可用 {after:,} B。已登记清单，逐项核对后执行。"]
text+=["", f"Chromium 磁盘准入线为 {gate:,} B。"+
       (f"当前高于该线 {after-gate:,} B。"
        if after>=gate else f"当前还差 {gate-after:,} B。245 后台队列保持运行。"),
       f"采样时可用内存为 {mem:,} B，按 245 规则可分配 {memory_cap:,} B。"+
       ("内存也达到 16 GiB 准入。原后台队列会自行转入构建。" if memory_cap>=16*gib else
        "内存尚未达到 16 GiB。245 后台队列仍按原频率复测。"),
       "","保留 240 的 Chromium 源码库和 245 的全部输入与队列。"
       "保留 G、T3、L0、L3、L3b，冻结的 L3 BOLT 前 ELF 和 E3 成对 profile，留出 TU、训练输入、T/D 发布资产与收据、"
       "技能、维护文档和 qemu-accel 补丁。237 原路径中的编译器警告配置文件仍供基准使用。"
       " [保留 SHA256](../../tools/bolt/results/task245/disk-cleanup/protected-before.json)","",
       "## 清理清单",""]
for name,rows in plans:
    text += [f"{name} 已登记 {len(rows)} 项，盘点 {sum(row['bytes'] for row in rows):,} B。"
             f" [逐项大小](../../tools/bolt/results/task245/disk-cleanup/{name})"]
if records:
    removed=sum(row["status"]=="removed" for row in records)
    text+=["",f"已删除 {removed} 项。存在硬链接或共享主机写入时，占用量和实际 df 增量可能不同。"
           " [逐项执行记录](../../tools/bolt/results/task245/disk-cleanup/deleted.jsonl)"]
if (e/"repository-audit.json").is_file():
    text+=["","Git 副本审计记录远端项目可达性、提交保存位置、以及因依赖或修改保留的目录。"
           " [仓库审计](../../tools/bolt/results/task245/disk-cleanup/repository-audit.json)"]
if (e/"repository-followon-audit.json").is_file():
    text+=["","[补充仓库审计](../../tools/bolt/results/task245/disk-cleanup/repository-followon-audit.json)"]
if (e/"repository-provider-audit.json").is_file():
    text+=["","[原共享对象库审计](../../tools/bolt/results/task245/disk-cleanup/repository-provider-audit.json)"]
if (e/"materialization-result.json").is_file():
    text+=["","已发表的 241 逐轮数据通过稀疏检出移出本地工作树。各组摘要与 245 读取的收据仍可用。"
           " [稀疏检出核对](../../tools/bolt/results/task245/disk-cleanup/materialization-result.json)"]
if complete:
    text+=["","[清理后 SHA256](../../tools/bolt/results/task245/disk-cleanup/protected-after.json)"]
text+=["","## 需要 root 权限的已完成构建根",""]
if roots:
    text+=["盘点大小是普通账号可读部分的下界。路径经过工作区和挂载点核对。","",
           "| 任务 | 属主 | 可读占用 B | 路径 |","| --- | --- | ---: | --- |"]
    for row in roots:
        text.append(f"| {row['task']} | {row['owners']} | {row['bytes']:,} | `{row['path']}` |")
    text+=["","\x60\x60\x60bash","sudo rm -rf "+" ".join(shlex.quote(row["path"]) for row in roots),"\x60\x60\x60"]
else:
    text+=["权限残留核对尚未完成。"]
text.append("")
path=r/"docs/bolt/245_disk_cleanup.md"
path.parent.mkdir(parents=True,exist_ok=True)
path.write_text("\n".join(text))
for script in local.glob("*.py"):
    shutil.copyfile(script,e/script.name)
cmd=[*git,"-C",r,"-c","user.name=Hao Lin","-c","user.email=hao.lin@samsung.com"]
def checked(*args,**kwargs):
    return sp.run([str(x) for x in (*cmd,*args)],check=True,timeout=120,**kwargs)
checked("add","docs/bolt/245_disk_cleanup.md","tools/bolt/results/task245/disk-cleanup")
checked("diff","--cached","--check")
if sp.run([str(x) for x in (*cmd,"diff","--cached","--quiet")]).returncode:
    checked("commit","-m","Record cleanup for Chromium build admission")
for delay in (0,8,12):
    time.sleep(delay)
    try:
        checked("fetch","--no-tags","origin","refs/heads/bolt-v4")
        checked("rebase","FETCH_HEAD")
        checked("push","origin","HEAD:refs/heads/bolt-v4")
        head=checked("rev-parse","HEAD",text=True,capture_output=True).stdout.strip()
        remote=checked("ls-remote","--heads","origin","refs/heads/bolt-v4",text=True,capture_output=True).stdout.split()
        if remote and head==remote[0]:
            (local/"published.txt").write_text(head+"\n")
            print(head,flush=True)
            break
    except sp.SubprocessError as error:
        print(error,flush=True)
else:
    raise SystemExit("Checkpoint saved locally, push still pending.")
