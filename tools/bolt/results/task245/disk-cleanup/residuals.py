"""Verify disposable RPMs and the paths that need the owner's privileges."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import pwd
import subprocess as sp
from urllib.request import Request,urlopen

from clean import a, allocated, base, e, git, load, mounts, opened, plan_row, protected_path, put, t240, w

def owner(number):
    try: return pwd.getpwuid(number).pw_name
    except KeyError: return str(number)

def roots():
    completed={
        228:"228_night.md",230:"230_weekend.md",232:"232_night.md",
    }
    rows=[]
    for item in (a/"task242/report/tools/bolt/results/task242/deleted.jsonl").read_text().splitlines():
        import json
        row=json.loads(item)
        if row["status"]!="partial or permissions": continue
        path=w/row["path"]
        if not path.is_dir() or path.resolve()!=path or protected_path(path): continue
        n=int(path.relative_to(w).parts[1].removeprefix("task"))
        if n not in completed: continue
        sp.run([*git,"-C",w,"cat-file","-e",base+":docs/bolt/"+completed[n]],check=True)
        if any(d==path or d.is_relative_to(path) for d in mounts()+opened()): continue
        size,incomplete=allocated(path)
        children=[p for p in path.iterdir() if not p.is_symlink()]
        accounts=sorted({owner(x.stat().st_uid) for x in (path,*children)})
        if set(accounts)=={owner(os.getuid())} and not incomplete:
            continue
        rows.append({"task":n,"owners":"/".join(accounts),"path":str(path),"bytes":size,
                     "lower_bound":incomplete,"remaining_roots":[str(x) for x in children]})
    put(e/"root-residuals.json",rows)

def cache():
    manifest=load(t240/"inputs-plan.json")["target"]
    index={Path(row["url"]).name:row for row in manifest.values()}
    def proof(path):
        row=index.get(path.name)
        if not row: return None
        try:
            with urlopen(Request(row["url"],method="HEAD"),timeout=7) as response:
                remote=response.headers.get("Content-Length")
                if response.status==200 and remote and int(remote)==path.stat().st_size==row["download_bytes"]:
                    return {"path":path,"url":row["url"],"rpm_sha256":row["digest"],"bytes":int(remote)}
        except (OSError,ValueError):
            return None
    with ThreadPoolExecutor(max_workers=6) as workers:
        verified=[row for row in workers.map(proof,sorted((t240/"rpms").glob("*.rpm"))) if row]
    data=[]
    lookup=[]
    for row in verified:
        result=plan_row(row["path"],"exact RPM still downloadable from the frozen snapshot","download-cache")
        if result:
            data.append(result)
            lookup.append({**row,"path":str(row["path"].relative_to(w))})
    put(e/"cache-plan.json",data)
    put(e/"download-proof.json",lookup)
    print("verified caches",len(data),sum(row["bytes"] for row in data),flush=True)

if __name__=="__main__":
    import sys
    {"roots":roots,"cache":cache}[sys.argv[1]]()
