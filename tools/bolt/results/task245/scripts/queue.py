"""Run one resource-admitted build or benchmark at a time and publish its checkpoint."""
import argparse
import fcntl
import gzip
import re
import shutil
import subprocess as sp
import sys
import time

from shared import gib, host, load, now, phases, root, save, watchdog, work

state_path=phases[245]/"state.json"
state=load(state_path) if state_path.is_file() else {}

def update(stage, **record):
    state[stage]={"at":now(),**record}
    save(state_path,state)

def publish():
    output=work/"publish.log"
    with output.open("a") as log:
        result=sp.run([sys.executable,"-B","publish.py"],stdout=log,stderr=sp.STDOUT,cwd=work)
    if result.returncode:
        print(f"Checkpoint publication returned {result.returncode}. Local evidence retained in {output}",flush=True)

def own_builds_active():
    args=["systemctl","--user","list-units","--state=running","--no-legend","--plain",
          "llvm-opt-task240-*","llvm-opt-task241-*","llvm-opt-task242-*","llvm-opt-task245-run-*"]
    return sorted(row.split()[0] for row in sp.check_output(args,text=True).splitlines() if row.strip())

def step(name, phase, script, args=(), *, space=1, min_gib=8, heavy=True, preptime=None, ceiling=None):
    if state.get(name,{}).get("status")=="PASS":
        return True
    threshold=watchdog+space*gib if heavy else 0
    while True:
        sample=host()
        busy=own_builds_active() if heavy else []
        if sample["free"]>=threshold and sample["memory_max"]>=min_gib*gib and not busy:
            break
        if state.get(name,{}).get("status")!="WAIT":
            update(name,status="WAIT",sample=sample,min_free=threshold,min_memory=min_gib*gib,other_llvm_units=busy)
            print(name,"waiting for admission",sample,busy,flush=True)
            publish()
        time.sleep(600)
    cap=sample["memory_max"] if heavy else min(6*gib,sample["memory_max"])
    if ceiling is not None:
        cap=min(cap,ceiling*gib)
    jobs=6 if cap>=16*gib else 4 if cap>=14*gib else 2
    command=[script,*[str(jobs) if arg=="@jobs" else arg for arg in args]]
    unit=f"llvm-opt-task245-run-{name.lower()}-{int(time.time())}"
    update(name,status="RUNNING",unit=unit,argv=command,sample=sample,allocated_memory_max=cap)
    publish()
    logs=work/"run-logs"
    logs.mkdir(exist_ok=True)
    log=logs/f"{name}.service.log"
    start=time.monotonic()
    reason=None
    invocation=["systemd-run","--user","--wait","--pipe","--unit",unit,"--working-directory",str(work),
          "--property=Nice=10","--property=IOSchedulingClass=idle","--property=MemorySwapMax=0",
          "--property=KillMode=control-group","--property=OOMPolicy=stop",
          f"--property=MemoryMax={cap}","--setenv=PYTHONDONTWRITEBYTECODE=1",
          sys.executable,"-u",*command]
    with log.open("wb") as output:
        job=sp.Popen(invocation,stdout=output,stderr=sp.STDOUT)
        while True:
            try:
                status=job.wait(timeout=15)
                break
            except sp.TimeoutExpired:
                current=host()
                if heavy and current["free"]<watchdog:
                    reason="磁盘看门狗低于 40 GiB"
                elif preptime and time.monotonic()-start>preptime:
                    reason="语料准备超过六小时"
                if reason:
                    sp.run(["systemctl","--user","stop",unit],timeout=40,check=False)
                    status=job.wait(timeout=45) or 1
                    break
    if status and not reason:
        log_tail=log.read_text(errors="replace").splitlines()
        reason=next((line for line in reversed(log_tail) if re.search(r"(?:Error|FAILED|GATE_FAILED):",line)),f"退出码 {status}")
    archive=phases[phase]/f"{log.name}.gz"
    try:
        with log.open("rb") as incoming,archive.open("wb") as compressed:
            with gzip.GzipFile(filename="",fileobj=compressed,mtime=0) as outgoing:
                shutil.copyfileobj(incoming,outgoing)
    except OSError as error:
        print(f"Service log archive warning: {error}. The local log stays at {log}",flush=True)
    update(name,status="FAIL" if status else "PASS",unit=unit,seconds=time.monotonic()-start,
           reason=reason,receipt=archive.name if archive.is_file() else str(log),sample=host())
    publish()
    return not status

def main():
    from plan import run
    with (work/"queue.lock").open("a") as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            ok=run(step,publish,state)
            update("queue",status="FINISHED" if ok else "STOPPED")
        except Exception as error:
            update("queue",status="FAIL",reason=str(error))
            raise
        finally:
            publish()

if __name__=="__main__":
    main()
