#!/usr/bin/env python3
"""Remove only verified root-owned build residues. Keep build evidence."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

W=Path("/home/linhao/Toolchain/development/llvm-optimize")
B=W.with_name(W.name+"-bolt")
MANIFEST=W/"archive/task174/C-sudo-manifest.json"
EXPECTED="1182e31367bda54f77f259c66a01d086b9811e8268f070195dccd2f66f1b5609"
KEEP={".git","evidence","results","rpms","srpms","g-profiles","ir-artifacts","logs","log",
      "profiles","proc","dev","sys","run",".ninja_log",".ninja_deps","cmakecache.txt",
      "sources","specs","build.ninja","rules.ninja"}
EVIDENCE=re.compile(r"(?i)(\.rpm$|\.(?:profraw|profdata|fdata)(?:\.xz)?$|\.bundle$|\.log(?:[.-]|$)|\.(?:json|jsonl|csv|tsv|md|patch|diff|stdout|stderr)$|^(?:logs?|build\.conf|gbs\.conf)$|\.txt(?:\.gz)?$|^(?:receipt|manifest|evidence|provenance|sha256|status))")

def safe(path):
    owner=next((r for r in (W,B) if path!=r and path.is_relative_to(r)),None)
    if owner is None or owner.resolve(strict=True)!=owner or path.resolve(strict=True)!=path:
        raise ValueError("unexpected workspace path")
    info=path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_dev!=owner.stat().st_dev:
        raise ValueError("not a same-filesystem directory")
    mountinfo=Path("/proc/self/mountinfo").read_text().splitlines()
    targets={Path(re.sub(r"\\([0-7]{3})",lambda m:chr(int(m[1],8)),r.split()[4]))
             for r in mountinfo}
    if any(target.is_relative_to(path) for target in targets):
        raise ValueError("mount present")
    proc=subprocess.run(["/usr/bin/lsof","-nP","-Fn"],capture_output=True,text=True,errors="replace",timeout=120)
    if proc.returncode not in (0,1) or not proc.stdout:
        raise ValueError("open-file check failed")
    if any(Path(line[1:].removesuffix(" (deleted)")).is_relative_to(path)
           for line in proc.stdout.splitlines() if line.startswith("n/")):
        raise ValueError("open file in candidate")
    return info

def prune(path,device):
    s=path.lstat()
    name=path.name.lower()
    if s.st_dev!=device or name in KEEP or (name!="cmakelists.txt" and EVIDENCE.search(name)):
        return 0
    if stat.S_ISDIR(s.st_mode):
        entries=list(path.iterdir())
        if any(p.name==".git" for p in entries):
            return 0
        amount=sum(prune(p,device) for p in entries)
        if s.st_uid==0:
            try:
                path.rmdir()
            except OSError:
                pass
        return amount
    if s.st_uid==0 and (stat.S_ISREG(s.st_mode) or stat.S_ISLNK(s.st_mode)):
        path.unlink()
        return s.st_blocks*512 if s.st_nlink==1 else 0
    return 0

if os.geteuid()!=0:
    raise SystemExit("Run only after reviewing this script and its manifest")
raw=MANIFEST.read_bytes()
if hashlib.sha256(raw).hexdigest()!=EXPECTED:
    raise SystemExit("manifest SHA256 changed")
for r in json.loads(raw):
    p=Path(r["path"])
    try:
        v=safe(p)
        if (v.st_dev,v.st_ino)!=(r["device"],r["inode"]):
            raise ValueError("directory identity changed")
        print(p,prune(p,v.st_dev),flush=True)
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        print("SKIP",p,e,flush=True)
subprocess.run(["/usr/bin/df","-B1","/home"],check=True)
