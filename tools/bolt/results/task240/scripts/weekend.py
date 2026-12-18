"""Run serial task 240 stages with cgroup limits, a disk guard and checkpoints."""
from datetime import datetime
import fcntl
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import time
from zoneinfo import ZoneInfo

from prepare import evidence, receipt, source, work, workspace

ZONE = ZoneInfo("America/Los_Angeles")
START = datetime(2026, 12, 19, tzinfo=ZONE)
END = datetime(2026, 12, 21, 7, tzinfo=ZONE)
GIB = 1024 ** 3
FLOOR = 40 * GIB
REPORT = work.parent / "report"
GIT = ["git", "-C", REPORT, "-c", "gc.auto=0", "-c", "maintenance.auto=false",
       "-c", "user.name=Hao Lin", "-c", "user.email=hao.lin@samsung.com"]
state = {}

def now():
    return datetime.now(ZONE)

def sample():
    available = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                         if line.startswith("MemAvailable:"))) * 1024
    page = os.sysconf("SC_PAGE_SIZE")
    return dict(time=now().isoformat(timespec="seconds"), free_bytes=shutil.disk_usage(work).free,
                available_bytes=available, memory_max=(available - 4 * GIB) // page * page,
                loadavg=os.getloadavg())

def read(name):
    file = evidence / name
    return json.loads(file.read_text()) if file.is_file() else None

def update(label, **values):
    state[label] = {**state.get(label, {}), **values}
    receipt("state.json", state)

def publish():
    from render_report import render
    render(state)
    sp.run([*GIT,"add","docs/bolt/240_weekend.md","tools/bolt/results/task240"],check=True,timeout=60)
    sp.run([*GIT,"diff","--cached","--check"],check=True,timeout=60)
    if sp.run([*GIT,"diff","--cached","--quiet"]).returncode:
        sp.run([*GIT,"commit","-m","Record Chromium training experiment checkpoint"],check=True,timeout=90)
    for delay in (0,45,90):
        if delay:
            time.sleep(delay)
        for step in (("fetch","--no-tags","origin","refs/heads/bolt-v4"),
                     ("rebase","FETCH_HEAD"),("push","origin","HEAD:refs/heads/bolt-v4")):
            if sp.run([*GIT,*step],timeout=180).returncode:
                break
        else:
            heads=sp.check_output([*GIT,"ls-remote","--heads","origin","refs/heads/bolt-v4"],text=True,timeout=90)
            head=sp.check_output([*GIT,"rev-parse","HEAD"],text=True).strip()
            if heads.split()[0] == head:
                (work/"published-bolt-v4.txt").write_text(head+"\n")
                return
    raise RuntimeError("bolt-v4 checkpoint push unavailable")

def checkpoint():
    try:
        publish()
    except (OSError, RuntimeError, sp.SubprocessError) as error:
        print(f"Checkpoint remains local: {error}", flush=True)

def stage_evidence(name):
    logs = {
        "l0": ["build-pgo-pgo-prepare", "build-pgo-ninja-gate", "build-pgo-ninja-clang",
               "build-pgo-ninja-gate-bolt", "build-pgo-ninja-bolt", "build-pgo-replay",
               "build-pgo-rewrite", "build-pgo-strip-all", "build-pgo-strip-gate"],
        "g1": ["build-g1-configure", "build-g1-instrumented-clang"],
        "g4-g5": ["build-l3-ninja-gate", "build-l3-ninja-clang", "build-l3-ninja-gate-bolt",
                  "build-l3-ninja-bolt", "build-l3-replay"],
        "g6-g7": ["build-l3-rewrite", "build-l3-strip-all", "build-l3-strip-gate"],
    }
    candidates=[(work / (stem + ".log"), stem) for stem in logs.get(name, [])]
    for stage_dir in (source/"build-pgo", source/"build-l3"):
        if name in {"l0","g6-g7"}:
            prefix=stage_dir.name
            candidates.extend([(stage_dir/"experiment-rewrite/bolt.log",prefix+"-bolt"),
                               (stage_dir/"experiment-strip.strip.log",prefix+"-llvm-strip")])
    for key in ("G2-first-failure.json","ir-first-failure.json","bolt-first-failure.json"):
        failure=read(key)
        if failure:
            path=work/"train"/failure["mode"]/failure.get("label","smoke")/"compiler.log"
            candidates.append((path,key.removesuffix(".json")))
    for path,stem in candidates:
        if path.is_file():
            with path.open("rb") as src,gzip.open(evidence/(stem+".log.gz"),"wb") as dst:
                shutil.copyfileobj(src,dst)

def stage(name, script, arguments, *, memory=10, disk=0, light=False, cap_time=None):
    if state.get(name, {}).get("status") == "PASS":
        return True
    while now() < END:
        obs = sample()
        admitted = obs["memory_max"] >= memory * GIB and obs["free_bytes"] >= FLOOR + disk * GIB
        with (evidence/"admission.jsonl").open("a") as stream:
            stream.write(json.dumps({**obs,"stage":name,"admitted":admitted})+"\n")
        if admitted:
            break
        if state.get(name,{}).get("status") != "WAIT":
            update(name,status="WAIT",sample=obs)
            checkpoint()
        time.sleep(max(0,min(600,(END-now()).total_seconds())))
    else:
        update(name,status="SKIP",reason="weekend deadline before admission")
        return False
    start = time.monotonic()
    unit = f"llvm-opt-task240-{name}-{int(time.time())}"
    maximum = min(obs["memory_max"], 6*GIB) if light else obs["memory_max"]
    jobs = 6 if maximum >= 16*GIB else 4 if maximum >= 14*GIB else 2
    cmd = [str(jobs) if item=="@jobs" else str(item) for item in arguments]
    log = work / f"{name}.service.log"
    runtime=max(1,int((END-now()).total_seconds()))
    if cap_time:
        runtime=min(runtime,cap_time)
    argv=["systemd-run","--user","--wait","--pipe","--working-directory",str(work),
          "--unit",unit,f"--property=MemoryMax={maximum}","--property=MemorySwapMax=0",
          "--property=OOMPolicy=stop","--property=KillMode=control-group","--property=Nice=10",
          "--property=IOSchedulingClass=idle",f"--property=RuntimeMaxSec={runtime}",
          "--setenv=PYTHONDONTWRITEBYTECODE=1"]
    if os.environ.get("SSH_AUTH_SOCK"):
        argv.append(f"--setenv=SSH_AUTH_SOCK={os.environ['SSH_AUTH_SOCK']}")
    update(name,status="RUNNING",sample=obs,unit=unit,memory_max=maximum,
           log=str(log.relative_to(workspace)),argv=[script,*cmd])
    checkpoint()
    watchdog=False
    with log.open("wb") as stream:
        child=sp.Popen([*argv,"/usr/bin/python3","-u",script,*cmd],stdout=stream,stderr=sp.STDOUT)
        while True:
            try:
                result=child.wait(timeout=10)
                break
            except sp.TimeoutExpired:
                row=sample()
                props=sp.run(["systemctl","--user","show",unit,"-p","MemoryCurrent","-p","MemoryPeak",
                              "-p","CPUUsageNSec"],capture_output=True,text=True).stdout
                watchdog=row["free_bytes"]<FLOOR
                row.update(unit=unit,systemd=props,disk_watchdog=watchdog)
                with (evidence/"resources.jsonl").open("a") as logbook:
                    logbook.write(json.dumps(row)+"\n")
                if watchdog:
                    sp.run(["systemctl","--user","stop",unit],timeout=45)
                    result=child.wait(timeout=45)
                    break
    with log.open("rb") as src,gzip.open(evidence/f"{name}.service.log.gz","wb") as dst:
        shutil.copyfileobj(src,dst)
    stage_evidence(name)
    update(name,status="PASS" if not result and not watchdog else "FAIL",
           returncode=result,seconds=time.monotonic()-start,watchdog=watchdog)
    checkpoint()
    return not result and not watchdog

def cleanup(name):
    directory=source/name
    if name not in {"build-pgo","build-g1","build-l3"} or not directory.resolve().is_relative_to(source.resolve()):
        raise ValueError(f"Unexpected cleanup path: {directory}")
    before=sample()["free_bytes"]
    for sub in ("CMakeFiles","lib","lib64","tools","projects","bin","ThinLTOCache"):
        path=directory/sub
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
    receipt(f"{name}-cleanup.json",{"before":before,"after":sample()["free_bytes"]})

def main():
    stages=[
        ("l0","llvm_stage.py",["--jobs","@jobs"],dict(memory=16,disk=80)),
        ("l0-chromium","benchmark.py",["chromium","--cpus",1,"--rounds",5,"--variants","T3","L0"],dict(light=True,memory=8)),
        ("l0-tizen","benchmark.py",["tizen30","--cpus",1,"--rounds",5,"--variants","T3","L0"],dict(light=True,memory=8)),
        ("l0-gate","compare.py",["l0"],dict(light=True,memory=8)),
        ("chromium-training","chromium_training.py",[],dict(light=True,memory=8,disk=34,cap_time=6*3600)),
        ("g1","training.py",["g1","--jobs","@jobs"],dict(memory=16,disk=50)),
        ("g2-g3","training.py",["g2-g3"],dict(memory=10,disk=5)),
        ("g4-g5","training.py",["g4-g5","--jobs","@jobs"],dict(memory=16,disk=50)),
        ("g6-g7","training.py",["g6-g7"],dict(memory=16,disk=12)),
        ("chromium-single","benchmark.py",["chromium","--cpus",1,"--rounds",5,"--variants","G","L0","L3"],dict(light=True,memory=8)),
        ("chromium-dual","benchmark.py",["chromium","--cpus",1,2,"--rounds",10,"--variants","G","L0","L3"],dict(memory=10)),
        ("tizen30","benchmark.py",["tizen30","--cpus",1,"--rounds",5,"--variants","L0","L3"],dict(light=True,memory=8)),
        ("tizen177","benchmark.py",["tizen177","--cpus",*range(1,8),"--rounds",10,"--variants","L0","L3"],dict(memory=10)),
        ("trace","compare.py",["trace"],dict(light=True,memory=8)),
        ("e3-summary","compare.py",["summary"],dict(light=True,memory=8)),
    ]
    for name,script,args,options in stages:
        if not stage(name,script,args,**options):
            update("full-admission",status="SKIP",reason=f"E3 在 {name} 未通过，完整构建未准入")
            return
        rm={"l0-gate":"build-pgo","g2-g3":"build-g1","g6-g7":"build-l3"}.get(name)
        if rm and not (evidence/f"{rm}-cleanup.json").is_file():
            cleanup(rm)
    before=sample()
    hours=(END-now()).total_seconds()/3600
    if before["free_bytes"]<FLOOR+128*GIB or hours<14:
        update("full-admission",status="SKIP",reason=
               f"完整构建需要可用 168 GiB 和约 14 小时。复测可用 {before['free_bytes']} B，剩余 {hours:.1f} 小时",sample=before)
        return
    trial=read("E3-result.json")
    if trial["close_candidate"] and hours>=17 and before["free_bytes"]>=FLOOR+148*GIB:
        if not stage("l3-rpm","l3-rpm.py",[],memory=16,disk=80,cap_time=3*3600):
            update("full-variant",status="FALLBACK",reason="L3 RPM 构建受阻，使用 T3")
    elif trial["close_candidate"]:
        update("full-variant",status="FALLBACK",reason="L3 RPM 的时间或额外磁盘余量不足，使用 T3")
    update("full-admission",status="PASS",reason="完整构建达到初始容量和时限")
    order=[("full-g1","G","01"),("full-t1","T","02")]
    if hours>=29:
        order.extend([("full-t2","T","03"),("full-g2","G","04")])
    for name,variant,serial in order:
        if not stage(name,"full-chromium.py",[variant,serial],memory=16,disk=128,cap_time=7*3600):
            return

if __name__=="__main__":
    state=read("state.json") or {}
    if sys.argv[1:]==["--report-only"]:
        checkpoint()
    else:
        if now()<START:
            raise SystemExit(f"Scheduled window opens at {START.isoformat()}")
        with (work/"weekend.lock").open("w") as stream:
            fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
            update("scheduler", status="RUNNING", started=now().isoformat())
            try:
                main()
            except Exception as exc:
                update("scheduler", status="FAIL", error=f"{type(exc).__name__}: {exc}")
                raise
            else:
                failed = any(row.get("status") == "FAIL" for name, row in state.items() if name != "scheduler")
                update("scheduler", status="STOPPED" if failed else "FINISHED", ended=now().isoformat())
            finally:
                checkpoint()
