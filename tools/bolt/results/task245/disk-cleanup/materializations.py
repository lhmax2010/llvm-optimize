"""Drop saved benchmark worktree materializations while keeping the Git evidence."""
import subprocess as sp
import sys
from clean import a, allocated, base, e, free, git, load, now, put, w

tree=a/"task241/report"
parent="tools/bolt/results/task241"

def g(*args):
    return sp.check_output([*git,"-C",tree,*args],text=True)
def plan():
    head=g("rev-parse","HEAD").strip()
    g("merge-base","--is-ancestor",head,base)
    if g("status","--porcelain","--untracked-files=no"):
        raise ValueError("The archived evidence checkout has local changes")
    target=tree/parent
    paths=[]
    for path in target.iterdir():
        if path.is_dir() and path.name.startswith(("chromium-","tizen30-","tizen177-")):
            entries=g("ls-files","--",str(path.relative_to(tree))).splitlines()
            if not entries:
                continue
            paths.append({"path":str(path.relative_to(w)),"pattern":"/"+str(path.relative_to(tree))+"/",
                          "bytes":allocated(path)[0],"tracked_entries":len(entries),
                          "head":head,"summary":(path/"summary.json").is_file()})
    put(e/"materialization-plan.json",paths)

def execute():
    paths=load(e/"materialization-plan.json")
    if not paths: return
    if any(row["head"]!=g("rev-parse","HEAD").strip() for row in paths):
        raise ValueError("Archived evidence changed before sparse adjustment")
    if g("status","--porcelain","--untracked-files=no"):
        raise ValueError("The archived evidence checkout has local changes")
    patterns=["/docs/bolt/241_parity2.md","/"+parent+"/"]
    for row in paths:
        patterns.append("!"+row["pattern"])
        if row["summary"]:
            patterns.append(row["pattern"]+"summary.json")
    initial=free()
    g("sparse-checkout","set","--no-cone",*patterns)
    if g("status","--porcelain","--untracked-files=no"):
        raise ValueError("Sparse adjustment introduced tracked changes")
    if any(not (tree/parent/required).is_file() for required in ("preserved.json","L3b-rewrite.json","benchmark-scores.json")):
        raise ValueError("The frozen 245 receipts were not materialized")
    put(e/"materialization-result.json",{"at":now(),"before":initial,"after":free(),
        "remaining_entries":{row["path"]:sum(x.is_file() for x in (w/row["path"]).rglob("*"))
                             for row in paths},"git_head":g("rev-parse","HEAD").strip(),"status":"PASS"})

if __name__=="__main__":
    {"plan":plan,"execute":execute}[sys.argv[1]]()
