"""Frozen inputs, scoped writes and command helpers for the parity queue."""
from datetime import datetime
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess

work=Path(__file__).resolve().parent
root=work.parents[2]
report=work.parent/"report"
old=root/"archive/task241/local"
prior=old.parent/"report/tools/bolt/results/task241"
t240=root/"archive/task240/local"
qb=root/"archive/task233/local"
gib=1024**3
watchdog=40*gib
phases={i:report/f"tools/bolt/results/task{i}" for i in (243,244,245)}
for directory in phases.values():
    directory.mkdir(parents=True,exist_ok=True)


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load(path):
    return json.loads(path.read_text())


def save(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+f".{os.getpid()}.tmp")
    temp.write_text(json.dumps(value,indent=2,sort_keys=True)+"\n")
    temp.replace(path)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def free():
    return shutil.disk_usage(work).free


def run(*argv, **kwargs):
    return subprocess.run([str(arg) for arg in argv],check=True,**kwargs)


def host():
    mem=int(next(row.split()[1] for row in Path("/proc/meminfo").read_text().splitlines()
                 if row.startswith("MemAvailable:")))*1024
    page=os.sysconf("SC_PAGESIZE")
    return {"at":now(),"mem_available":mem,"memory_max":max(0,min(mem-8*gib,20*gib))//page*page,
            "free":free()}
