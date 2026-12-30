import argparse
import json
import shutil
import subprocess as sp
from pathlib import Path
import sys
from acquire import DATA, OUT, digest, git
from probe import PREFIX

def overlay(ref, target, origin=None):
    origin=origin or DATA/"R/root"/PREFIX
    target.mkdir(parents=True,exist_ok=True)
    if not any(target.iterdir()):
        shutil.copytree(origin,target,dirs_exist_ok=True,symlinks=True)
    mapped={}
    skipped=[]
    for row in git("diff","--name-status","base.."+ref,"--","libstdc++-v3/include").splitlines():
        status,src = row.split("\t")
        rel=src.removeprefix("libstdc++-v3/include/").removeprefix("std/")
        if rel=="precompiled/stdc++.h":
            rel=next(origin.glob("*/bits/stdc++.h")).relative_to(origin).as_posix()
        if rel in ("Makefile.am","Makefile.in","bits/version.def"):
            skipped.append(src)
            continue
        assert status in ("A","M"),row
        if status=="M":
            baseline=sp.check_output(["git","-C",DATA/"gcc","show","base:"+src])
            assert (origin/rel).read_bytes()==baseline,src
        else:
            assert not (origin/rel).is_file(),src
        payload=sp.check_output(["git","-C",DATA/"gcc","show",ref+":"+src])
        dest=target/rel
        assert not dest.is_symlink()
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_bytes(payload)
        mapped[rel]={"source":src,"sha256":digest(dest),"change":status}
    return {"status":"SYNTHETIC","revision":git("rev-parse",ref).strip(),
            "header_count":len([p for p in target.rglob("*") if p.is_file()]),"mapped":mapped,"excluded_non_install_paths":skipped}

if __name__=="__main__":
    ref, label = sys.argv[1:]
    result=overlay(ref,DATA/"e/headers"/label)
    (OUT/f"e-overlay-{label}.json").write_text(json.dumps(result,indent=2)+"\n")
    print(label,result["header_count"],len(result["mapped"]))
