"""Remove inventoried scratch data without overlapping task 241 timing rounds."""
import csv
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import time

local = Path(__file__).resolve().parent
w = local.parents[2]
a = w / "archive"
r = local.parent / "report"
evidence = r / "tools/bolt/results/task242"
old = a / "task239/report/tools/bolt/results/task239"
lab = a / "task241/local"
safety = lab / "benchmark-disk.lock"
git = ["git", "-c", "gc.auto=0", "-c", "maintenance.auto=false"]
protected = {
    "archive/task241": "all E5, L4/L5, scoring and reduced Chromium inputs, outputs, reports, and scratch",
    "archive/task242": "cleanup plan, process, hashes and report",
    "archive/task240": "pinned LLVM source, LLVM snapshot and ARM sysroots, 15 E3 inputs, receipts, baseline scores and Chromium source objects",
    "archive/task237/local/sysroot": "fixed Chromium root for corpus generation and full builds",
    "archive/task237/local/chromium": "benchmark warning mappings, generated headers and GN-associated data",
    "archive/task237/local/inputs": "40 Chromium holdout inputs",
    "archive/task237/local/bin-G": "G compiler and linker",
    "archive/task237/local/root-exec.sh": "Chromium root launcher",
    "archive/task237/local/chromium-set.py": "Chromium generated-header and preprocessing driver",
    "archive/task237/local/chromium-inputs.json": "Chromium holdout manifest",
    "archive/task237/local/gn-argv.json": "saved QB GN parameters",
    "archive/task237/local/T3-llvm-worker.log": "product G1/G4 CMake recipe",
    "archive/task236/local/1260642/x86_64/chromium.txt": "known compiled training source and Ninja target receipt",
    "archive/task229/local/compilers/B3": "benchmark loader and libraries",
    "archive/task229/report": "177/30 TU manifests and results",
    "archive/task233/local/base/tizen-base-dev_20261214.053025/elf/x86_64-clang": "frozen T3",
    "archive/keep-196/profiles": "published raw T/D profiles",
    "archive/keep-196/tools/D": "frozen BOLT, strip and instrumentation runtime",
    "archive/keep-196/evidence": "training and profile receipts",
    "archive/task217-supplement/candidate": "published manifest, compressed assets and source recovery",
    "archive/task232/local/qemu": "qemu-accel candidate and PHDR checker",
    "archive/task232/local/replay/D-fixed-QB-patchelf": "fixed patchelf for E5 guards",
    "archive/task232/local/replay/T-after-patchelf": "legacy patchelf for E5 guards",
    "archive/task232/report": "qemu-accel patch",
    "archive/task239/report": "skill code, fixtures and prior cleanup records",
    "archive/task215/native-dryrun/source": "nested tracked LLVM checkout",
    "archive/task214/native-server-fixture/source": "nested tracked LLVM checkout",
    "archive/task214/native-server-fixture/source-toy": "nested tracked synthetic checkout",
    "llvm": "original LLVM checkout with local packaging edits",
    "temp/foreign-artifacts": "files outside this project's ownership",
    "tools/skills/tizen-llvm-offline-profile": "maintenance code and fixtures",
    "docs/workflow": "maintenance workflow",
    ".git": "bolt-v4 object database and worktree metadata",
}
protected.update({
    ".." + "/llvm-optimize-bolt": "bolt-v4 main worktree",
})


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    temp = path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(value, indent=2, sort_keys=True)+"\n")
    temp.replace(path)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def now():
    return datetime.now().astimezone().isoformat()


def free():
    return shutil.disk_usage(w).free


def stored_pins():
    items = {}
    with (old/"kept-before.tsv").open() as stream:
        for row in csv.DictReader(stream,delimiter="\t"):
            if row["role"] not in {"T0","T1","T-B0","T-B1","T-B3","B3"}:
                items[row["path"]]=row["sha256"]
    prior = a/"task240/report/tools/bolt/results/task240"
    for name in ("training-plan.json","chromium-training-inputs.json"):
        for row in read(prior/name):
            items[str(Path(row["path"]).relative_to(w))]=row["sha256"]
    for row in read(a/"task241/report/tools/bolt/results/task241/preserved.json").values():
        items[row["path"]]=row["sha256"]
    items["archive/task241/local/e5/L3b.clang"]=read(
        a/"task241/report/tools/bolt/results/task241/L3b-rewrite.json")["elf_sha256"]
    for directory in ("tools/skills/tizen-llvm-offline-profile","docs/workflow"):
        for path in sorted((a/"task239/report"/directory).rglob("*")):
            if path.is_file() and not path.is_symlink() and "__pycache__" not in path.parts:
                items[str(path.relative_to(w))]=None
    for name in ("usr/bin/clang-22","lib64/ld-linux-x86-64.so.2"):
        items[f"archive/task229/local/compilers/B3/{name}"]=None
    return items


def pins(items, previous=None):
    cache={}
    rows={}
    for name, expected in sorted(items.items()):
        path=w/name
        if not path.resolve().is_relative_to(w):
            raise ValueError(f"Preserved path escaped the workspace: {name}")
        info=path.stat()
        key=info.st_dev, info.st_ino
        if key not in cache:
            cache[key]=sha(path)
        actual=cache[key]
        if (expected is not None and actual!=expected) or (previous and previous[name]!=actual):
            raise ValueError(f"Protected SHA256 mismatch: {name}")
        rows[name]=actual
    return rows


def git_out(directory, *args, check=True):
    return sp.run([*git,"-C",directory,*args],check=check,capture_output=True,text=True)


def build_plan(items, recursive=False):
    evidence.mkdir(parents=True,exist_ok=True)
    roots={Path(w/key).resolve() for key in protected}
    roots.update(w/key for key in items)
    tracks=git_out(w,"worktree","list","--porcelain").stdout
    roots.update(Path(line[9:]) for line in tracks.splitlines() if line.startswith("worktree ") and line[9:]!=str(w))
    roots.update(point for point in mounts() if point.is_relative_to(w))
    ancestors={parent for root in roots for parent in root.parents}

    def protected_tree(path):
        return path in roots or any(parent in roots for parent in path.parents)

    def collides(path):
        return path in ancestors or protected_tree(path)

    direct={}
    for entry in (local/"candidates.tsv").read_text().splitlines():
        if entry and not entry.startswith("#"):
            target,reason=entry.split("\t",1)
            direct[target]=reason
    with (old/"future-debug-rpms.tsv").open() as stream:
        for row in csv.DictReader(stream,delimiter="\t"):
            direct[row["one_path_per_inode"]]="obsolete debug RPM"
    for main in (w/"archive",w/"temp") if recursive else ():
        for dirname,dirs,files in os.walk(main,followlinks=False):
            current=Path(dirname)
            dirs[:]=[name for name in dirs if name!=".git" and not protected_tree(current/name)]
            rel=current.relative_to(w)
            old_project=rel.parts[0]=="temp" or (len(rel.parts)>1 and
                re.match(r"task\d",rel.parts[1]) and int(re.match(r"task(\d+)",rel.parts[1])[1])<240)
            if not old_project:
                continue
            for d in tuple(dirs):
                path=current/d
                if d in {"BUILDROOT","BUILD-ROOTS","BUILD","RPMS","SRPMS","__pycache__"} or d.startswith("out.chrome."):
                    if not collides(path):
                        direct[str(path.relative_to(w))]="completed build, extracted package or temporary output"
                        dirs.remove(d)
            for filename in files:
                if re.search(r"-(?:debuginfo|debugsource)-.*\.rpm$",filename):
                    direct[str((current/filename).relative_to(w))]="obsolete debug RPM"
    cached={}
    for line in (local/"inventory.tsv").read_text().splitlines():
        if "\t" in line:
            amount,name=line.split("\t",1)
            if amount.isdecimal():
                cached[name]=int(amount)
    tracked={w/name for name in git_out(w,"ls-files","-z").stdout.split("\0") if name}
    tracked_parents={parent for path in tracked for parent in path.parents}
    plan=[]
    for name,reason in sorted(direct.items(),key=lambda x:(len(Path(x[0]).parts),x[0])):
        path=w/name
        if not path.exists() and not path.is_symlink():
            continue
        if path.resolve()!=path or not path.is_relative_to(w) or collides(path):
            continue
        # A nested Git checkout can contain unpushed data. A directory with
        # checkout metadata requires its own provenance check.
        if (path/".git").exists() or any(parent.name==".git" for parent in path.parents):
            continue
        if any(path.is_relative_to(w/row["path"]) for row in plan):
            continue
        if path in tracked or path in tracked_parents:
            continue
        parent=git_out(path if path.is_dir() else path.parent,"rev-parse","--show-toplevel",check=False)
        if parent.returncode==0 and Path(parent.stdout.strip())!=w:
            inner=Path(parent.stdout.strip())
            if git_out(inner,"ls-files","--",str(path.relative_to(inner))).stdout:
                continue
        info=path.lstat()
        if not path.is_dir():
            amount, partial=info.st_blocks*512,False
        elif name in cached:
            amount, partial=cached[name],False
        else:
            size=sp.run(["du","-sx","-B1","--",path],capture_output=True,text=True)
            if not size.stdout:
                continue
            amount,partial=int(size.stdout.split()[0]),bool(size.returncode)
        plan.append({"path":name,"reason":reason,"allocated_bytes":amount,
                     "partial_size":partial,"device":info.st_dev,"inode":info.st_ino})
    plan.sort(key=lambda row:-row["allocated_bytes"])
    write(evidence/"delete-plan.json",plan)
    with (evidence/"protected-paths.tsv").open("w") as stream:
        stream.write("path\treason\n")
        for name,reason in sorted(protected.items()):
            stream.write(f"{name}\t{reason}\n")
        for name in sorted(items):
            stream.write(f"{name}\tSHA256-pinned input or deliverable\n")
    return plan


def pack_plan():
    with (old/"future-duplicate-packs.tsv").open() as stream:
        rows=list(csv.DictReader(stream,delimiter="\t"))
    plan=[]
    for row in rows:
        dest=w/row["destination"]
        kept=w/row["retained_copy"]
        if not (dest.is_file() and kept.is_file()) or dest.resolve()!=dest or kept.resolve()!=kept:
            continue
        if not dest.is_relative_to(w/"temp") or not kept.is_relative_to(w/"temp"):
            continue
        if dest.name!=kept.name or dest.stat().st_size!=kept.stat().st_size:
            continue
        if not dest.samefile(kept):
            plan.append({**row,"dest_allocated_bytes":dest.stat().st_blocks*512})
    write(evidence/"pack-plan.json",plan)
    return plan


def consolidate_pack_copies(plan):
    trusted={}
    receipts=evidence/"pack-results.json"
    records=read(receipts) if receipts.exists() else []
    done={row["destination"] for row in records if "timed out" not in row["status"]}
    for path in sorted(evidence.glob("fsck-*.txt")):
        lines=path.read_text().splitlines()
        if len(lines)>=2 and lines[1].startswith("exit "):
            trusted[Path(lines[0])]=lines[1]=="exit 0"
    for row in plan:
        if row["destination"] in done:
            continue
        dest=w/row["destination"]
        kept=w/row["retained_copy"]
        before=free()
        status="preserved"
        try:
            if not dest.is_file() or not kept.is_file() or dest.samefile(kept):
                status="already consolidated or absent"
            else:
                for gitdir in sorted({path.parents[2] for path in (dest,kept)}):
                    if gitdir not in trusted:
                        try:
                            result=sp.run([*git,"--git-dir",gitdir,"fsck","--connectivity-only","--no-dangling"],
                                          capture_output=True,text=True,timeout=360)
                            code,output=result.returncode,result.stdout+result.stderr
                        except sp.TimeoutExpired:
                            code,output=124,"Connectivity check timed out after 360 seconds.\n"
                        trusted[gitdir]=code==0
                        (evidence/f"fsck-{len(trusted)}.txt").write_text(
                            f"{gitdir}\nexit {code}\n"+ "\n".join(line.rstrip() for line in output.splitlines())+"\n")
                original=[(p.stat().st_ino,p.stat().st_size,p.stat().st_mtime_ns) for p in (dest,kept)]
                if not all(trusted[path.parents[2]] for path in (dest,kept)):
                    status="fsck did not verify both repositories"
                elif sha(dest)!=row["sha256"] or sha(kept)!=row["sha256"]:
                    status="pack SHA256 differs"
                else:
                    with safety.open("a") as lease:
                        fcntl.flock(lease,fcntl.LOCK_EX)
                        current=[(p.stat().st_ino,p.stat().st_size,p.stat().st_mtime_ns) for p in (dest,kept)]
                        if original!=current or any(item in (dest,kept) for item in opened()):
                            raise OSError("pack changed or was opened during verification")
                        before=free()
                        temp=dest.with_name(dest.name+".task242-link")
                        try:
                            os.link(kept,temp)
                            temp.replace(dest)
                        finally:
                            if temp.exists() and temp.samefile(kept):
                                temp.unlink()
                        status="hardlinked"
        except (OSError,sp.SubprocessError) as error:
            status=f"preserved after {error}"
        records=[old for old in records if old["destination"]!=row["destination"]]
        records.append({**row,"status":status,"before":before,"after":free()})
        write(receipts,records)
        print(status,row["destination"],records[-1]["after"]-before,flush=True)


def mounts():
    result=sp.check_output(["findmnt","--raw","-rn","-o","TARGET"],text=True)
    return [Path(re.sub(r"\\x([0-9A-Fa-f]{2})",lambda m:chr(int(m[1],16)),line))
            for line in result.splitlines()]


def opened():
    paths=[]
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid!=os.getuid():
                continue
            entries=[proc/"cwd",*(proc/"fd").iterdir()]
            for item in entries:
                try:
                    name=os.readlink(item).removesuffix(" (deleted)")
                    if name.startswith(str(w)+"/"):
                        paths.append(Path(name))
                except OSError:
                    continue
        except OSError:
            continue
    return paths


def before_deletion():
    # The worker that started before this continuation cannot take the lock.
    # Let it exit naturally; all later benchmark rounds use the common lock.
    original="llvm-opt-task241-e5-chromium-1797875158.service"
    while sp.run(["systemctl","--user","is-active","--quiet",original]).returncode==0:
        print(f"{now()} waiting for the pre-lock Chromium worker",flush=True)
        time.sleep(30)


def deletion(plan, items):
    records=local/"deleted.jsonl"
    settled={json.loads(line)["path"] for line in records.read_text().splitlines()} if records.exists() else set()
    roots={Path(w/name).resolve() for name in (*protected,*items)}
    ancestors={parent for root in roots for parent in root.parents}
    for row in plan:
        if row["path"] in settled:
            continue
        path=w/row["path"]
        with safety.open("a") as lease:
            fcntl.flock(lease,fcntl.LOCK_EX)
            before=free()
            detail=""
            if path in ancestors or path in roots or any(parent in roots for parent in path.parents):
                status="protected"
            elif not path.exists():
                status="absent"
            elif (path.resolve()!=path or not path.is_relative_to(w) or
                  (path.lstat().st_dev,path.lstat().st_ino)!=(row["device"],row["inode"])):
                status="changed"
            elif any(point==path or point.is_relative_to(path) for point in mounts()):
                status="mount"
            elif any(item==path or item.is_relative_to(path) for item in opened()):
                status="open"
            else:
                result=sp.run(["rm","-rf","--one-file-system","--",path],capture_output=True,text=True)
                detail=result.stderr[-2500:]
                status="removed" if not path.exists() and result.returncode==0 else "partial or permissions"
            output={**row,"status":status,"before":before,"after":free(),"detail":detail,"at":now()}
            with records.open("a") as stream:
                stream.write(json.dumps(output)+"\n")
            print(status,row["path"],output["after"]-before,flush=True)
    shutil.copyfile(records,evidence/"deleted.jsonl")


def main():
    items=stored_pins()
    if sys.argv[1:] in (["plan"],["scan"]):
        write(evidence/"df-before.json",{"at":now(),"free":free()})
        plan=build_plan(items,recursive=sys.argv[1]=="scan")
        packs=pack_plan()
        print(len(plan),sum(row["allocated_bytes"] for row in plan),flush=True)
        print(len(packs),sum(row["dest_allocated_bytes"] for row in packs),flush=True)
        return
    if sys.argv[1:]!=["execute"]:
        raise ValueError("Usage: cleanup.py plan|execute")
    before_deletion()
    initial=read(evidence/"df-before.json")
    baseline=evidence/"preserved-before.json"
    if baseline.is_file():
        first=read(baseline)
        if set(first)!=set(items):
            raise ValueError("Preserved file set changed since the execution checkpoint")
    else:
        with safety.open("a") as lease:
            fcntl.flock(lease,fcntl.LOCK_EX)
            first=pins(items)
            write(baseline,first)
    deletion(read(evidence/"delete-plan.json"),items)
    consolidate_pack_copies(read(evidence/"pack-plan.json"))
    with safety.open("a") as lease:
        fcntl.flock(lease,fcntl.LOCK_EX)
        after=pins(items,first)
        write(evidence/"preserved-after.json",after)
    final={"status":"PASS","before":initial["free"],"after":free(),"asset_count":len(after),"at":now()}
    write(evidence/"completion.json",final)
    write(local/"complete.json",final)
    print(final,flush=True)


if __name__=="__main__":
    main()
