"""Scoped cleanup for task 245's pending Chromium build."""
import collections
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
from datetime import datetime

local=Path(__file__).resolve().parent
w=local.parents[2]
a=w/"archive"
r=local.parent/"cleanup-report"
e=r/"tools/bolt/results/task245/disk-cleanup"
t240=a/"task240/local"
t241=a/"task241/local"
t245=a/"task245/local"
old=a/"task242/report/tools/bolt/results/task242"
prior=t241.parent/"report/tools/bolt/results/task241"
base="86116da82bdb836cc41eb006156b9e4252c23ee6"
git=["git","-c","gc.auto=0","-c","maintenance.auto=false","-c","core.fsmonitor=false"]
e.mkdir(parents=True,exist_ok=True)

protected={a/"task245",a/"task242",a/"task239/report",t240/"chromium",t240/"root",t240/"llvm-source",
           t240/"inputs",t240/"instrumentation-support",t240/"train/projects",t241/"preserved",
           a/"task240/report",a/"task241/report",a/"task229/report",a/"task229/local/compilers/B3",
           a/"task237/local/sysroot",a/"task237/local/bin-G",a/"task237/local/inputs",a/"task233/local",
           a/"task236/local/1260642",a/"keep-196",a/"task232/local/qemu",a/"task232/report",
           a/"task217-supplement/candidate",w/"llvm",w/".git",w/"tools/skills",w/"docs/workflow",
           w/"temp/foreign-artifacts"}
tracked=sp.check_output([*git,"-C",w,"ls-files","-z"],text=True)
protected.update(w/path for path in tracked.split("\0") if path)
worktrees=sp.check_output([*git,"-C",w,"worktree","list","--porcelain"],text=True)
protected.update(Path(row[9:]) for row in worktrees.splitlines() if row.startswith("worktree ") and row[9:]!=str(w))

def load(path): return json.loads(path.read_text())
def now(): return datetime.now().astimezone().isoformat(timespec="seconds")
def free(): return shutil.disk_usage(w).free
def put(path,doc):
    temp=path.with_name(path.name+".tmp")
    temp.write_text(json.dumps(doc,indent=2,sort_keys=True)+"\n")
    temp.replace(path)
def sha(path):
    with path.open("rb") as stream: return hashlib.file_digest(stream,"sha256").hexdigest()

def pins():
    # Old generated Chromium headers belonged to the retired output tree.
    # The 245 runners consume the frozen preprocessed inputs and warning map.
    previous=load(old/"preserved-after.json")
    wanted={name:digest for name,digest in previous.items()
            if not (name.startswith("archive/task237/local/chromium/") and "/out.chrome." in name)}
    for name,record in load(prior/"preserved.json").items():
        wanted[record["path"]]=record["sha256"]
    wanted["archive/task241/local/e5/L3b.clang"]=load(prior/"L3b-rewrite.json")["elf_sha256"]
    wanted["archive/task237/local/chromium/build/config/warning_suppression.txt"]=None
    for name in ("D-fixed-QB-patchelf","T-after-patchelf"):
        wanted[f"archive/task232/local/replay/{name}"]=None
    for name in ("llvm-bolt","libbolt_rt_instr.a"):
        wanted[f"archive/keep-196/tools/D/{name}"]=None
    for path in sorted((a/"keep-196/evidence").rglob("*")):
        if path.is_file() and not path.is_symlink():
            wanted[str(path.relative_to(w))]=None
    for name in ("additional-training.json","heldout-inputs.json"):
        found=a/"task245/report/tools/bolt/results/task244"/name
        if found.exists():
            rows=load(found)
            if isinstance(rows,dict): rows=[row for group in rows.values() for row in group]
            for row in rows: wanted[str(Path(row["path"]).relative_to(w))]=row["sha256"]
    for tree in ("e6-inputs","worker-logs"):
        for path in (t245/tree).rglob("*"):
            if path.is_file() and not path.is_symlink():
                wanted.setdefault(str(path.relative_to(w)),None)
    return wanted

wanted=pins()
protected.update(w/name for name in wanted)
ancestors={parent for path in protected for parent in path.parents}

def protected_path(path):
    return path in ancestors or path in protected or any(parent in protected for parent in path.parents)

def fingerprint():
    out={}
    cache={}
    for name,expected in sorted(wanted.items()):
        path=w/name
        if not path.resolve().is_relative_to(w):
            raise ValueError(f"Protected digest escaped workspace: {name}")
        info=path.stat()
        key=info.st_dev,info.st_ino
        if key not in cache: cache[key]=sha(path)
        digest=cache[key]
        if expected is not None and expected!=digest:
            raise ValueError(f"Preserved asset differs from its receipt: {name}")
        out[name]=digest
    # Check the pinned compiler-bearing Chromium source objects separately.
    for revision in ("d51652eb47a2e10766135ae5bc6e4e3df2304a34","1724232c54a704e69fbc7e321d81f5cd5deaac23","93b0402cf7960845e1696727c4f23e8eee712a6f"):
        raw=sp.check_output([*git,"-C",t240/"chromium","cat-file","commit",revision])
        out["chromium-source@"+revision]=hashlib.sha256(raw).hexdigest()
    return out

def mounts():
    return [Path(line) for line in sp.check_output(["findmnt","-rn","-o","TARGET"],text=True).splitlines()]

def opened():
    paths=[]
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid!=os.getuid(): continue
            for entry in (proc/"cwd",*(proc/"fd").iterdir()):
                try:
                    raw=os.readlink(entry).removesuffix(" (deleted)")
                    if raw.startswith(str(w)+"/"):
                        paths.append(Path(raw))
                except OSError: pass
        except OSError: pass
    return paths

def allocated(path):
    if not path.is_dir(): return path.stat().st_blocks*512,False
    result=sp.run(["du","-x","-B1","-s","--",path],capture_output=True,text=True,timeout=180)
    return int(result.stdout.split()[0]),bool(result.returncode)

def plan_row(path,reason,kind="scratch"):
    if not path.exists(): return None
    if (path.resolve()!=path or not path.is_relative_to(w) or protected_path(path)
        or any(point==path or point.is_relative_to(path) for point in mounts())):
        return None
    size,partial=allocated(path)
    info=path.stat()
    return {"path":str(path.relative_to(w)),"bytes":size,"partial":partial,"reason":reason,
            "kind":kind,"device":info.st_dev,"inode":info.st_ino}

def scratch_plan():
    items={}
    def add(paths,reason):
        for path in paths: items[path]=reason
    add([t241/"compilers/L4",t241/"compilers/L5",t241/"training/L4",t241/"training/L5"],"retired L4/L5 clang, merged profiles and stage trees")
    add([*t241.glob("llvm-source/build-*"),*t240.glob("llvm-source/build-*")],"completed experimental LLVM build tree")
    add([*t241.glob("e5/L4b*"),*t241.glob("e5/L5b*"),*t241.glob("e5/L3-replay*"),
         *t241.glob("e5/L3b-*.accel"),t241/"e5/L3b.prestrip"],"retired variants or reproducible BOLT scratch")
    add([t240/"train/clang-instrumented",*t240.glob("train/bolt/*/*.fdata"),
         *t240.glob("train/ir/*/*.profraw")],"per-input training intermediate, merged profile and PASS receipts retained")
    add([*t241.glob("inputs/train241-*.ii"),t240/"benchmark-tmp",t241/"benchmark-tmp",
         *t240.glob("chromium/out.chrome.*"),*t241.glob("chromium/out.chrome.*"),
         *(a/"task237/local/chromium").glob("out.chrome.*")],"temporary benchmark or obsolete training output")
    # Task 241 had no later consumer for its Chromium checkout. Task 240
    # retains all three revisions, and the phase-1 queue uses that checkout.
    add([t241/"chromium"],"disposable Chromium checkout; task 240 keeps the pinned revisions")
    # Logs identical to the gzip payload already tracked in the archived report.
    import gzip
    for path in t241.glob("*.service.log"):
        tracked=prior/(path.name+".gz")
        if tracked.is_file() and gzip.decompress(tracked.read_bytes())==path.read_bytes():
            add([path],"verified byte-identical to the archived remote service log")
    rows=[]
    for path,reason in items.items():
        row=plan_row(path,reason)
        if row: rows.append(row)
    rows.sort(key=lambda row:-row["bytes"])
    put(e/"scratch-plan.json",rows)
    print("scratch",len(rows),sum(row["bytes"] for row in rows),flush=True)

def execute(listname):
    records=local/"deleted.jsonl"
    settled={json.loads(line)["path"] for line in records.read_text().splitlines()} if records.exists() else set()
    plan=load(e/listname)
    for row in plan:
        if row["path"] in settled: continue
        path=w/row["path"]
        initial=free()
        note=""
        if (listname=="repository-provider-plan.json" and row is plan[-1] and
            any((w/earlier["path"]).exists() for earlier in plan[:-1])):
            status="retained because a linked checkout remains"
        elif protected_path(path) or not path.exists() or path.resolve()!=path:
            status="path changed, protected or missing"
        elif (path.stat().st_dev,path.stat().st_ino)!=(row["device"],row["inode"]):
            status="identity changed"
        elif any(point==path or point.is_relative_to(path) for point in mounts()):
            status="mounted"
        elif any(item==path or item.is_relative_to(path) for item in opened()):
            status="open"
        else:
            result=sp.run(["rm","-rf","--one-file-system","--",path],capture_output=True,text=True)
            status="removed" if result.returncode==0 and not path.exists() else "partial or skipped"
            note=result.stderr[-2000:]
        output={**row,"at":now(),"status":status,"before":initial,"after":free(),"detail":note}
        with records.open("a") as stream:
            stream.write(json.dumps(output)+"\n")
        print(status,row["path"],output["after"]-initial,flush=True)
    shutil.copyfile(records,e/"deleted.jsonl")

def direct_check():
    before=load(e/"protected-before.json")
    after=fingerprint()
    if before!=after: raise ValueError("Protected SHA256 manifest changed")
    put(e/"protected-after.json",after)
    put(e/"completion.json",{"at":now(),"free":free(),"verified":len(after),"status":"PASS"})

if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="plan":
        if not (e/"initial.json").exists(): put(e/"initial.json",{"at":now(),"free":free()})
        scratch_plan()
        put(e/"protected-before.json",fingerprint())
    elif mode=="execute":
        execute(sys.argv[2])
    elif mode=="verify":
        direct_check()
