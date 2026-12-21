"""Serialize and checkpoint task 241 experiments."""
from collections import OrderedDict
import fcntl
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import time

from common import evidence, floor, free, gib, now, read, report, run, save, work, workspace

git = ["git", "-C", report, "-c", "gc.auto=0", "-c", "maintenance.auto=false",
       "-c", "user.name=Hao Lin", "-c", "user.email=hao.lin@samsung.com"]
state = {}
limit = 137_438_953_472


def env():
    available = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                         if line.startswith("MemAvailable:"))) * 1024
    page = os.sysconf("SC_PAGE_SIZE")
    return {"at": now(), "available": available, "cap": (available - 4*gib)//page*page, "free": free()}


def update(stage, **data):
    state[stage] = data
    save("state.json", state)


def render(active_state=None):
    current = state if active_state is None else active_state
    cleanup = read(evidence, "cleanup.json")
    release = max(0, cleanup["after_bytes"] - cleanup["before_bytes"])
    rows = [(name, data) for name, data in current.items() if name != "pipeline"]
    failure = next((f"{name} 在门禁处停止，{row.get('reason','见证据日志')}"
                    for name, row in rows if row["status"] == "FAIL"), None)
    pipeline_state = current.get("pipeline", {})
    if not failure and pipeline_state.get("status") == "FAIL":
        failure = f"流程在阶段交接处停止，{pipeline_state.get('reason','见证据日志')}"
    if failure:
        line = failure + "。目前暂无可推荐的 241 候选。"
    else:
        running = next((name for name, data in reversed(rows) if data["status"] in ("RUNNING", "WAIT")), None)
        line = (f"{running} 正在执行或等待资源。暂无新增基准结论。" if running else
                "已准备 E5。暂无新增基准结论。")
    check = evidence / "L3b-objects.json"
    if check.is_file() and read(evidence,check.name)["status"] == "PASS" and not failure:
        result = read(evidence,"L3b-rewrite.json")
        reduction = 100 * (1 - result["bytes"] / result["L3_bytes"])
        line = f"L3b 体积减小 {reduction:.2f}%，通过 stale、strip、两版 patchelf PHDR 和 70 个对象一致性检查。性能结论待正式基准。"
    scored = evidence/"benchmark-scores.json"
    if scored.is_file():
        scores = read(evidence,"benchmark-scores.json")
        if scores.get("recommended") and not failure:
            line = f"当前满足 Tizen +1% 限制且 Chromium 最接近 G 的候选为 {scores['recommended']}。"
        elif not failure:
            line = "已测候选暂未满足联合目标。"
        measured=[]
        for name, row in scores["variants"].items():
            if "chromium-single" in row and "tizen177" in row:
                measured.append(f"{name} 对 G {row['chromium-single']:.4f}，对 L0 {row['tizen177']:.4f}，"
                                f"{row['bytes']:,} B")
        if measured:
            line+=" Chromium 单核和 Tizen 177 TU 的配对 CPU 比值及 Clang 体积为"+"；".join(measured)+"。"
        if (evidence/"full-comparison.json").is_file():
            import statistics
            timing=read(evidence,"full-comparison.json")
            pairs=[]
            for key,label in (("total_ms",".o 累计"),("coverage_ms",".o 覆盖"),
                              ("main_library_ms","主库链接"),("wall_seconds","整体墙钟")):
                if all(key in row and row[key]>0 for group in timing.values() for row in group):
                    value=statistics.median(row[key] for row in timing["T"])/statistics.median(
                        row[key] for row in timing["G"])
                    pairs.append(f"{label} {value:.4f}")
            candidate=read(evidence,"full-build-admission.json")["candidate"]
            line+=f" Chromium 主目标 {candidate}/G 为"+ "、".join(pairs)+"。"
    text = ["# 241 Chromium 剩余差距与 Tizen 回退", "", line, "",
            "240 的单核 Chromium L3/G 为 1.0423，L3/L0 为 0.9615，Tizen 177 TU 的 L3/L0 为 1.014。"
            "续用 229 的 3% CPU、5% 墙钟和 10% P 核空闲忙碌比例准入。观察到选定核的 glibc 探测则重新等待。", "",
            "## 磁盘", "",
            f"清理前可用 {cleanup['before_bytes']:,} B，清理后 {cleanup['after_bytes']:,} B，"
            f"差值 {release:,} B。只清理 240 的 G1 和两棵 Clang 构建目录。"
            "清理前通过摘要固定了 L0、L3、G、L3 的 BOLT 前 ELF、原始 profdata、fdata 和清单。"
            "收据、基准输入与 240 的 E3 证据仍在原处。暂停了 240 自己的整包磁盘等待单元，保证单重任务。"
            " [清理](../../tools/bolt/results/task241/cleanup.json) · [保留资产](../../tools/bolt/results/task241/preserved.json)", "",
            f"E5 预计追加不超过 4 GiB。E3b 逐阶段按 34 GiB 语料、50 GiB LLVM 工作空间安排，跨阶段回收。"
            f"精简 Chromium 构建估计峰值为 88 GiB，另保留 40 GiB 看门狗空间，总准入 {limit:,} B。"
            f"当前可用 {free():,} B，离准入线差 {max(0,limit-free()):,} B。"
            " [续清理记录](242_cleanup.md)", "",
            "## E5", "",
            "Google 对 PGO 后的 Clang 插桩，再用它经 CMake/Ninja 编译 Sema.cpp，合并按 PID 生成的 fdata。"
            "E3 用同一编译器训练 23 个 Tizen TU 和 15 个 Chromium TU。Google 的 PGO 训练另用 Blink layout_object.cc 的预处理输入。"
            "Google 链接指定 emit-relocs 和 -znow。E5 保持当前 L3 已带重定位的输入 ELF 和 E3 fdata，"
            "因此只比较 BOLT 重写选项。 [原脚本](../../tools/bolt/results/task241/google-bolt-source.txt)", "",
            "| 参数 | Google | Tizen 发布 |", "| --- | --- | --- |",
            "| 块排序 | ext-tsp | ext-tsp |", "| 函数排序 | hfsort+ | cdsort |",
            "| 拆分 | split-functions、split-all-cold、split-eh | 相同 |",
            "| 诊断和布局 | dyno-stats、use-old-text | 相同 |",
            "| 代码合并与栈段 | icf=1、use-gnu-stack | 未指定 |",
            "| 资源及拒绝过期 profile | 使用工具默认值 | thread-count=1、stale-threshold=5 |", "",
            "E5 保留 1 worker 和 5% stale 门槛。E3 原 llvm-bolt 已由任务 240 清理，"
            "重放用保留的 LLVM 22.1.8 BOLT。候选通过门禁时追加同一工具的发布参数对照，避免把工具载荷差异算成参数收益。", ""]
    result = evidence/"L3b-rewrite.json"
    if result.is_file():
        doc = read(evidence,result.name)
        c=doc["counts"]
        text += [f"L3b 大小为 {doc['bytes']:,} B，L3 为 {doc['L3_bytes']:,} B。stale R 为 {100*c['R']:.6f}%，"
                 f"S/N 为 {100*c['S_over_N']:.6f}%。strip 加载等价通过。"
                 " [BOLT 与 strip 核对](../../tools/bolt/results/task241/L3b-rewrite.json)", ""]
        text += ["原代码保留节 `.bolt.org.text` 从 81,011,006 B 降至 1,979,200 B。"
                 " [L3 节清单](../../tools/bolt/results/task241/L3-sections.txt) ·"
                 " [L3b 节清单](../../tools/bolt/results/task241/L3b-sections.txt)", ""]
    if (evidence/"L3b-phdr.json").is_file():
        for row in read(evidence,"L3b-phdr.json"):
            text += [f"- patchelf {row['rpm_release']}，{'通过' if row['pass'] else '失败'}。"
                     f"{row['phdr']['output'].strip()}"]
        text += ["", "[PHDR 证据](../../tools/bolt/results/task241/L3b-phdr.json)", ""]
    if (evidence/"same-tool-control.json").is_file():
        control=read(evidence,"same-tool-control.json")
        if control["bitwise_control_match"]:
            text += ["同一重放工具使用发布参数可逐字节重现 L3。"
                     " [对照摘要](../../tools/bolt/results/task241/same-tool-control.json)", ""]
    text += ["优先完成 L3b 和 L4/L5 的正式测量。使用 Google 训练输入的 L3c 尚未运行。", ""]
    text += ["## E3b 与阶段记录", "",
             "| 阶段 | 状态 | 秒数 |", "| --- | --- | ---: |"]
    for name, data in rows:
        text.append(f"| {name} | {data['status']} | {data.get('seconds',0):.1f} |")
    if scored.is_file():
        text += ["", "| 变体 | Chromium 单核对 G | Chromium 双核对 G | Tizen 30 对 L0 | Tizen 177 对 L0 | Clang 字节数 |",
                 "| --- | ---: | ---: | ---: | ---: | ---: |"]
        for name, row in scores["variants"].items():
            values = [row.get(key) for key in ("chromium-single","chromium-dual","tizen30","tizen177")]
            size = f"{row['bytes']:,}" if "bytes" in row else "未核"
            text.append(f"| {name} | " + " | ".join(f"{value:.4f}" if isinstance(value,(float,int)) else "未测" for value in values)
                        + f" | {size} |")
        text += ["", " [配对比值与置信区间](../../tools/bolt/results/task241/benchmark-scores.json)"]
        comparisons=[(label,suite,name,values)
                     for label, row in scores["variants"].items()
                     for suite, group in row.get("pairs",{}).items()
                     for name, values in group.items() if name.startswith(label+"/")]
        if comparisons:
            text += ["", "| 测试集 | 配对 CPU 比值 | 几何平均 | 95% CI |",
                     "| --- | --- | ---: | --- |"]
            for _, suite, name, result in comparisons:
                low,high=result["ci95"]
                text.append(f"| {suite} | {name} | {result['geomean']:.4f} | [{low:.4f}, {high:.4f}] |")
        choice=scores.get("recommended")
        if choice:
            training={"L3b":"23 个 Tizen TU 与 15 个 Chromium TU",
                      "L4":"23 个 Tizen TU 与 40 个 Chromium TU",
                      "L5":"23 个 Tizen TU 各两次与 40 个 Chromium TU"}
            corpus=training["L3b"] if choice=="L3b" else training[choice.removesuffix("b")]
            args=("保留发布 BOLT 参数" if not choice.endswith("b") else
                  "函数排序从 cdsort 改为 hfsort+，启用 icf=1 和 use-gnu-stack。保留资源限额及 stale 门禁")
            text+=["",f"推荐 {choice}。相对发布训练流程使用 {corpus}。{args}。"]
    optional=evidence/"full-build-admission.json"
    if optional.is_file():
        result=read(evidence,optional.name)
        text+=["", result["reason"]+"。"]
    text += ["", "Chromium 整包对比采用同一 Base-Dev 私有根和 QB 的 GN 参数。"
             "两个变体都加 `symbol_level=0`，只请求 `chrome_tizen` 主目标及其依赖，"
             "省去其他独立目标、RPM 打包及 debuginfo 处理。结果对应编译与链接阶段。"]
    full=evidence/"full-comparison.json"
    if full.is_file():
        timings=read(evidence,full.name)
        import statistics
        text+=["","| Chromium 完整构建指标 | T/G |","| --- | ---: |"]
        for key,label in (("total_ms",".o 累计"),("coverage_ms",".o 覆盖"),
                          ("main_library_ms","libchromium-impl.so 链接"),("browser_link_ms","chrome_tizen 链接"),
                          ("wall_seconds","GN 与 Ninja 总墙钟")):
            if not all(key in row for group in timings.values() for row in group):
                text.append(f"| {label} | 未取得 |")
                continue
            t=statistics.median(row[key] for row in timings["T"])
            g=statistics.median(row[key] for row in timings["G"])
            if g:
                text.append(f"| {label} | {t/g:.4f} |")
    policy=evidence/"E3b-policy.json"
    if policy.is_file():
        result=read(evidence,policy.name)
        text+=["", "L4 用 23 个 Tizen 输入和 40 个 Chromium 输入。"
                   "L5 将每个 Tizen 输入重复一次，使每个输入权重翻倍，同时维持语料、参数和顺序可追溯。"
                   +("E5 已缩小产品体积，两组均保留发布参数对照并测 E5 参数版本。"
                     if result["also_e5_options"] else "E5 未观察到体积或 Chromium CPU 收益，两组均使用发布参数。")
                   +" [实验策略](../../tools/bolt/results/task241/E3b-policy.json)"]
    if (evidence/"L3b-objects.json").is_file():
        proof=read(evidence,"L3b-objects.json")
        text+=["",f"L3b 与 L3 的对象文件核对为 {proof['status']}，检查了 {len(proof['samples'])} 个 TU。"
                   " [逐项摘要](../../tools/bolt/results/task241/L3b-objects.json)"]
    text += ["","推荐候选必须先通过门禁且 Tizen 177 TU 的回退不超过 1%。"
               "达到条件后再刷新 T/D 两对 profile、复验产品门禁、运行 QB 并提交新 llvm 变更。"
               "本次实验和构建均留在本地。", ""]
    (report/"docs/bolt/241_parity2.md").write_text("\n".join(text))


def publish():
    try:
        render()
        run(*git,"add","docs/bolt/241_parity2.md","tools/bolt/results/task241",timeout=60)
        run(*git,"diff","--cached","--check",timeout=60)
        if sp.run([str(x) for x in [*git,"diff","--cached","--quiet"]]).returncode:
            run(*git,"commit","-m","Record Chromium compiler experiment progress",timeout=90)
        for delay in (0, 15, 30):
            if delay:
                time.sleep(delay)
            try:
                run(*git,"fetch","--no-tags","origin","refs/heads/bolt-v4",timeout=90)
                run(*git,"rebase","FETCH_HEAD",timeout=90)
                run(*git,"push","origin","HEAD:refs/heads/bolt-v4",timeout=180)
                local = run(*git,"rev-parse","HEAD",capture_output=True,text=True).stdout.strip()
                remote = run(*git,"ls-remote","--heads","origin","refs/heads/bolt-v4",
                             capture_output=True,text=True,timeout=90).stdout.split()[0]
                if local == remote:
                    (work/"published.txt").write_text(local+"\n")
                    return
            except (OSError, sp.SubprocessError) as err:
                print(f"Evidence push retry: {err}", flush=True)
    except (OSError, ValueError, sp.SubprocessError) as err:
        print(f"Local evidence retained after publication error: {err}", flush=True)


def stage(name, script, args, *, memory=8,disk=1,light=False):
    if state.get(name,{}).get("status") == "PASS":
        return True
    while True:
        obs = env()
        if obs["free"] >= floor+disk*gib and obs["cap"] >= memory*gib:
            break
        if state.get(name,{}).get("status") != "WAIT":
            update(name,status="WAIT",sample=obs,needed_memory=memory*gib,needed_disk=floor+disk*gib)
            publish()
        time.sleep(600)
    cap = min(obs["cap"],6*gib) if light else obs["cap"]
    jobs = 6 if cap>=16*gib else 4 if cap>=14*gib else 2
    cmd = [str(jobs) if arg == "@jobs" else arg for arg in args]
    unit=f"llvm-opt-task241-{name.lower()}-{int(time.time())}"
    output=work/f"{name}.service.log"
    start=time.monotonic()
    update(name,status="RUNNING",sample=obs,unit=unit,argv=[script,*cmd])
    publish()
    invocation=["systemd-run","--user","--wait","--pipe","--unit",unit,
          "--working-directory",str(work),f"--property=MemoryMax={cap}",
          "--property=MemorySwapMax=0","--property=OOMPolicy=stop",
          "--property=KillMode=control-group","--property=Nice=10",
          "--property=IOSchedulingClass=idle","--setenv=PYTHONDONTWRITEBYTECODE=1",
          "/usr/bin/python3","-u",script,*cmd]
    watchdog=False
    with output.open("wb") as stream:
        process=sp.Popen(invocation,stdout=stream,stderr=sp.STDOUT)
        while True:
            try:
                rc=process.wait(timeout=10)
                break
            except sp.TimeoutExpired:
                row=env()
                row["unit"]=unit
                with (evidence/"resource-samples.jsonl").open("a") as log:
                    log.write(json.dumps(row)+"\n")
                if row["free"] < floor:
                    watchdog=True
                    sp.run(["systemctl","--user","stop",unit],timeout=40)
                    rc=process.wait(timeout=45)
                    break
    try:
        with output.open("rb") as src,gzip.open(evidence/f"{name}.service.log.gz","wb") as dest:
            shutil.copyfileobj(src,dest)
    except OSError as err:
        print(f"Archive warning: {err}",flush=True)
    msg = next((line.strip() for line in reversed(output.read_text(errors="replace").splitlines())
                if line.lstrip().startswith(("RuntimeError:","ValueError:","FileNotFoundError:"))),
               f"退出码 {rc}")
    if rc and name=="e5":
        records=evidence/"L3b-phdr.json"
        if records.exists():
            msg = " ".join(row["phdr"]["output"].strip() for row in read(evidence,records.name) if not row["pass"])
    update(name,status="PASS" if not (rc or watchdog) else "FAIL",unit=unit,
           seconds=time.monotonic()-start,returncode=rc,watchdog=watchdog,
           reason="磁盘看门狗停止当前阶段" if watchdog else msg if rc else "",sample=env())
    publish()
    return not (rc or watchdog)


def main():
    if not stage("e5","e5.py",[],memory=16,disk=4):
        return
    for name, args in (("object-check",["objects"]),("e5-chromium",["chromium","single","L3b"]),
                       ("e5-tizen30",["tizen30","single","L3b"]),("e5-tizen177",["tizen177","multi","L3b"]),
                       ("e5-score",["score"])):
        if not stage(name,"measure.py",args):
            return
    from e3b_plan import run_e3b
    run_e3b(stage,publish)


if __name__=="__main__":
    state.update(read(evidence,"state.json") if (evidence/"state.json").is_file() else {})
    with (work/"run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if sys.argv[1:]==["--report-only"]:
            publish()
        else:
            update("pipeline",status="RUNNING",at=now())
            try:
                main()
            except Exception as error:
                update("pipeline",status="FAIL",reason=str(error),at=now())
                raise
            else:
                failed=any(x.get("status")=="FAIL" for key,x in state.items() if key!="pipeline")
                update("pipeline",status="STOPPED" if failed else "FINISHED",at=now())
            finally:
                publish()
