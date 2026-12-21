"""Paths and evidence helpers for the isolated task 241 experiment."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
from zoneinfo import ZoneInfo

work = Path(__file__).resolve().parent
workspace = work.parents[2]
report = work.parent / "report"
evidence = report / "tools/bolt/results/task241"
old = workspace / "archive/task240/local"
prior = workspace / "archive/task240/report/tools/bolt/results/task240"
root = old / "root"
source = old / "llvm-source"
keep = work / "preserved"
gib = 1024 ** 3
floor = 40 * gib
zone = ZoneInfo("America/Los_Angeles")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(name, doc):
    path = evidence / name
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    temp.replace(path)


def read(base, name):
    return json.loads((base / name).read_text())


def now():
    return datetime.now(zone).isoformat()


def free():
    return shutil.disk_usage(work).free


def run(*args, **kwargs):
    return sp.run([str(arg) for arg in args], check=True, **kwargs)
