"""Filesystem boundaries for the workspace-only cleanup."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

A = Path(__file__).resolve().parent
W = A.parents[1]
B = W.with_name(W.name + "-bolt")
ROOTS = W, B
DEVICES = {r: r.stat().st_dev for r in ROOTS}

def df():
    v = os.statvfs("/home")
    return {"total": v.f_blocks*v.f_frsize, "used": (v.f_blocks-v.f_bfree)*v.f_frsize,
            "available": v.f_bavail*v.f_frsize}

def save(path,data):
    target=A/path
    tmp=target.with_name(target.name+".new")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    tmp.replace(target)

def log(path,data):
    with (A/path).open("a") as stream:
        print(json.dumps(data,ensure_ascii=False),file=stream,flush=True)

def scope(path):
    p=Path(path)
    r=next((r for r in ROOTS if p!=r and p.is_relative_to(r)),None)
    if r is None or r.resolve(strict=True)!=r or p.parent.resolve(strict=True)!=p.parent:
        raise ValueError(f"Path escapes the workspace or has a symbolic-link component: {p}")
    info=p.lstat()
    if info.st_dev!=DEVICES[r]:
        raise ValueError(f"Path crosses a filesystem boundary: {p}")
    if not stat.S_ISLNK(info.st_mode) and p.resolve(strict=True)!=p:
        raise ValueError(f"Aliased path: {p}")
    return info

def mounts():
    return {Path(re.sub(r"\\([0-7]{3})",lambda m:chr(int(m[1],8)),row.split()[4]))
            for row in Path("/proc/self/mountinfo").read_text().splitlines()}

def open_paths():
    # Kernel lsof metadata is filtered to the two project roots. No external
    # process working directory or file is accessed via its pathname.
    r=subprocess.run(["/usr/bin/lsof","-nP","-Fn"],capture_output=True,text=True,errors="replace",timeout=90)
    if r.returncode not in (0,1) or not r.stdout:
        raise ValueError("Open-file check did not return usable results")
    return {p for row in r.stdout.splitlines() if row.startswith("n/")
            and (p:=Path(row[1:].removesuffix(" (deleted)")))
            and any(p.is_relative_to(root) for root in ROOTS)}

def checked(path,opens,points):
    s=scope(path)
    if any(x.is_relative_to(path) for x in opens|points) or path in points:
        raise ValueError(f"Open file or nested mount in {path}")
    return s

def identity(path):
    s=scope(path)
    if not stat.S_ISREG(s.st_mode):
        raise ValueError(f"Expected regular file: {path}")
    with path.open("rb") as f:
        sha=hashlib.file_digest(f,"sha256").hexdigest()
    return {"path":str(path),"bytes":s.st_size,"allocated_bytes":s.st_blocks*512,
            "sha256":sha,"device":s.st_dev,"inode":s.st_ino,
            "links":s.st_nlink,"uid":s.st_uid}

def allocated(path):
    cmd=subprocess.run(["/usr/bin/du","-x","-B1","-s","--",str(path)],
                       capture_output=True,text=True)
    return int(cmd.stdout.split()[0]) if cmd.stdout else 0
