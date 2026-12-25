"""Run one resource-admitted build or benchmark at a time and publish its checkpoint."""
import fcntl
import gzip
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import time

from gate_status import CorrectnessGate, diagnostic_gate, gate_message
from shared import gib, host, load, now, phases, save, watchdog, work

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

def mark(name,status,reason):
    old=state.get(name,{})
    if old.get("status") not in ("PASS","FAIL","EXPECTED_FAIL","INVALID") and (old.get("status"),old.get("reason"))!=(status,reason):
        update(name,status=status,reason=reason)
        publish()


def step(name, phase, script, args=(), *, space=1, min_gib=8, heavy=True, preptime=None,
         ceiling=None, wait=True, defer_code=None, failure_receipt=None, probe_only=False):
    previous=state.get(name,{})
    if previous.get("status")=="PASS":
        return True
    if previous.get("status") in ("FAIL","EXPECTED_FAIL","INVALID"):
        if previous.get("correctness_gate") and not diagnostic_gate(name,previous.get("reason","")):
            raise CorrectnessGate(previous["reason"])
        return False
    if previous.get("status")=="WAIT" and previous.get("retry_at",0)>time.time():
        return None
    threshold=watchdog+space*gib if heavy else 0
    while True:
        sample=host()
        busy=own_builds_active() if heavy else []
        if sample["free"]>=threshold and sample["memory_max"]>=min_gib*gib and not busy and not probe_only:
            break
        if state.get(name,{}).get("status")!="WAIT" or state[name].get("min_memory")!=int(min_gib*gib):
            update(name,status="WAIT",sample=sample,min_free=threshold,min_memory=int(min_gib*gib),other_llvm_units=busy)
            print(name,"waiting for admission",sample,busy,flush=True)
            publish()
        if not wait:
            return None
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
          "--property=KillMode=control-group",
          f"--property=OOMPolicy={'continue' if failure_receipt is not None else 'stop'}",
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
    lines=log.read_text(errors="replace").splitlines() if status else []
    gate=gate_message(status,lines) if not reason else None
    if status and not reason:
        reason=gate or next((line for line in lines if line.startswith("fatal:")),None) or next(
            (line for line in reversed(lines) if re.search(r"(?:Error|FAILED|GATE_FAILED):",line)),
            f"退出码 {status}")
    archive=phases[phase]/f"{log.name}.gz"
    try:
        with log.open("rb") as incoming,archive.open("wb") as compressed:
            with gzip.GzipFile(filename="",fileobj=compressed,mode="wb",mtime=0) as outgoing:
                shutil.copyfileobj(incoming,outgoing)
    except OSError as error:
        print(f"Service log archive warning: {error}. The local log stays at {log}",flush=True)
    link_oom=False
    if status and failure_receipt is not None:
        from chromium_pair import link_memory_failure
        from full import tail_lines
        failure=load(failure_receipt) if failure_receipt.is_file() else {}
        link_oom=bool(failure.get("link_memory_failure"))
        launch_file=failure_receipt.with_name(failure_receipt.name.replace("-failure.json","-launch.json"))
        if not link_oom and any("oom-kill" in line.lower() for line in lines):
            tail=failure.get("tail") or (tail_lines(Path(load(launch_file)["log"])) if launch_file.is_file() else [])
            link_oom=link_memory_failure([*tail,"out of memory"])
            if tail:
                save(failure_receipt,{**failure,"tail":tail,"link_memory_failure":link_oom})
    deferred=defer_code is not None and status==defer_code
    diagnostic=diagnostic_gate(name,gate) if gate else None
    update(name,status="WAIT" if deferred else diagnostic or ("FAIL" if status else "PASS"),
           unit=unit,seconds=time.monotonic()-start,reason=reason,
           receipt=archive.name if archive.is_file() else str(log),sample=host(),allocated_memory_max=cap,
           correctness_gate=bool(gate) and not diagnostic,diagnostic_gate=bool(diagnostic),link_memory_failure=link_oom,**({"retry_at":time.time()+900} if deferred else {}))
    publish()
    if gate and not diagnostic:
        raise CorrectnessGate(f"{name}: {gate}")
    return None if deferred else not status

def migrate():
    from chromium_pair import pair_path, resized
    if state.get("bolt-C",{}).get("status")=="FAIL":
        row=state["bolt-C"]
        status=diagnostic_gate("bolt-C",row.get("reason",""))
        if status:
            update("bolt-C",**{**row,"status":status,"correctness_gate":False,"diagnostic_gate":True})
    if pair_path.is_file():
        pair=load(pair_path)
        if pair.get("protocol")!=2:
            reason="Old main-target run compiled four objects and omitted libchromium-impl.so"
            for name,row in list(state.items()):
                if name.startswith(f"chromium-p{pair['generation']:02d}j") and row["status"]=="PASS":
                    update(name,**{**row,"status":"INVALID","reason":reason})
                    path=phases[245]/(name.replace("chromium-","full-",1)+".json")
                    if path.is_file():
                        save(path,{**load(path),"status":"INVALID","validity":"FAIL","reason":reason})
                elif name.startswith(f"chromium-p{pair['generation']:02d}j") and row["status"]=="WAIT":
                    update(name,**{**row,"status":"SUPERSEDED","reason":reason})
            save(pair_path,{**resized(pair,pair["jobs"],reason),"protocol":2})
    row=state.get("E6-corpus",{})
    if row.get("status")=="FAIL" and "https://review.tizen.org/git/" in row.get("reason",""):
        log=phases[244]/row["receipt"]
        saved=log.with_name("E6-corpus-anonymous-fetch-failure.log.gz")
        if log.is_file():
            shutil.copyfile(log,saved)
        failure=phases[244]/"corpus-first-failure.json"
        if failure.is_file():
            failure.replace(failure.with_name("corpus-anonymous-fetch-failure.json"))
        update("previous-E6-corpus-https",status="SUPERSEDED",previous={**row,"receipt":saved.name})
        del state["E6-corpus"]
        if state.get("E6",{}).get("status")=="BLOCKED":
            del state["E6"]


def main():
    from plan import run
    with (work/"queue.lock").open("a") as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            previous=state.pop("chromium-01-G",None)
            if previous:
                update("previous-chromium-admission",status="SUPERSEDED",previous=previous)
            for name, row in list(state.items()):
                if name.startswith("chromium-") and row.get("status")=="FAIL" and "has no attribute 'SimpleQueue'" in row.get("reason",""):
                    original=phases[245]/row["receipt"]
                    saved=original.with_name(original.name.replace(".log.gz","-python-import-failure.log.gz"))
                    if original.is_file():
                        shutil.copyfile(original,saved)
                    update(f"previous-{name}-python-import",status="SUPERSEDED",
                           previous={**row,"receipt":saved.name})
                    del state[name]
            recovery=phases[245]/"chromium-source-recovery.json"
            for name,row in list(state.items()):
                if (recovery.is_file() and load(recovery)["status"]=="PASS" and name.startswith("chromium-")
                        and row.get("status")=="FAIL" and "checkout" in row.get("reason","")
                        and "128" in row.get("reason","")):
                    original=phases[245]/row["receipt"]
                    saved=original.with_name(original.name.replace(".log.gz","-shallow-checkout-failure.log.gz"))
                    if original.is_file():
                        shutil.copyfile(original,saved)
                    update(f"previous-{name}-checkout",status="SUPERSEDED",
                           previous={**row,"receipt":saved.name})
                    del state[name]
            migrate()
            update("queue",status="RUNNING",policy="candidate-gates-and-validated-chromium",sample=host())
            publish()
            ok=run(step,publish,state,mark)
            update("queue",status="FINISHED" if ok else "INCOMPLETE")
        except CorrectnessGate as error:
            update("queue",status="STOPPED",reason=str(error),correctness_gate=True)
        except Exception as error:
            update("queue",status="FAIL",reason=str(error))
            raise
        finally:
            publish()

if __name__=="__main__":
    main()
