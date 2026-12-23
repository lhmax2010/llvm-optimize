"""Consolidate recoverable old local clones into the two retained object stores."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tarfile

from clean import a, e, git, local, mounts, now, opened, plan_row, protected_path, put, sha, w

old_names=(
 "hq-463c9a13/repo","hq-review-104-20261116/repo","rebase-359934-20261111-r6/source",
 "hybrid-link-20261015/source","hybrid-link-20261015/apply-check","hybrid-sandbox-20261019/prepare",
 "hybrid-sandbox-20261019/remote-check","llvm-optimize-intranet-20261020/llvm","bolt-v4-20261013/v41",
 "review-20261102/source","arm-archive-stage1-c-newrepo-20261010/c1-export-repository",
 "debuglink-tb20261026/source","bolt-on-hybrid-20261024/source","runpath-fix-20261026/source",
 "rebase-359934-20261106/source","oldtext-final-20261027/source","llvm-archivefix-submission-20260928",
 "llvm-archivefix-submission-v2-20261009","llvm-strip-submission-20261009","llvm-archivefix-v2-apply-check",
 "gerrit-upload-20261113/source","hardening-ps4-20261114/source","archive-followup-review-20261014/submit-work",
 "ps5-session-110-20261116/source","hq-review-105-20261116/source","hq-review-105-20261116/trial-361624",
 "ps5-final-109-20261116/source","ps5-final-111-20261116/source","ps5-helper-114/source",
 "ps5-helper-118/source","ps5-helper-122/source","ps5-helper-126/source","single-change-20261114/source",
)
recovery=local/"recovery"
recovery.mkdir(exist_ok=True)
environment={**os.environ,"GIT_TERMINAL_PROMPT":"0",
             "GIT_SSH_COMMAND":"ssh -o BatchMode=yes -o ConnectTimeout=10"}

def g(path,*args,check=True,timeout=90,**kwargs):
    return sp.run([str(s) for s in [*git,"-C",path,*args]],check=check,timeout=timeout,env=environment,**kwargs)

def text(path,*args,**kwargs): return g(path,*args,text=True,capture_output=True,**kwargs).stdout

def remote_check():
    output={}
    for key,path,refs in (("llvm",w/"llvm",("refs/heads/tizen_base",)),
                          ("bolt-v4",w,("refs/heads/bolt-v4","refs/heads/main"))):
        answer=text(path,"ls-remote","--exit-code","origin",*refs,timeout=30)
        output[key]=[row.split() for row in answer.splitlines() if row.strip()]
        if not all(any(value[1]==ref for value in output[key]) for ref in refs):
            raise ValueError(f"Cannot establish {key} from its remote")
    put(e/"remotes.json",output)

def capture_checkout(path,stamp):
    old=text(path,"rev-parse","HEAD").strip()
    delta=g(path,"diff","--binary","HEAD",capture_output=True,timeout=90).stdout
    names=g(path,"ls-files","-z","--others","--exclude-standard",capture_output=True,timeout=90).stdout.split(b"\0")
    unknown=[]
    for raw in names:
        if not raw: continue
        relative=Path(os.fsdecode(raw))
        real=path/relative
        if relative.is_absolute() or ".." in relative.parts or not real.parent.resolve().is_relative_to(path):
            raise ValueError("Untracked export is outside this checkout")
        unknown.append((relative,real))
    if sum(real.lstat().st_size for _,real in unknown)>128*1024**2:
        raise ValueError("Untracked files exceed the small recovery archive budget")
    recorded={"path":str(path.relative_to(w)),"head":old,"untracked_count":len(unknown)}
    if delta:
        out=recovery/(stamp+".patch")
        out.write_bytes(delta)
        recorded["patch"]={"file":out.name,"sha256":sha(out)}
    if unknown:
        out=recovery/(stamp+".untracked.tar.xz")
        with tarfile.open(out,mode="w:xz",dereference=False) as bundle:
            for relative,real in unknown:
                bundle.add(real,arcname=str(relative),recursive=False)
        recorded["untracked"]={"file":out.name,"sha256":sha(out)}
    return recorded

def present(repo, ids):
    if not ids: return set()
    result=g(repo,"cat-file","--batch-check=%(objectname) %(objecttype)",
             input="\n".join(sorted(set(ids)))+"\n",text=True,capture_output=True)
    return {line.split()[0] for line in result.stdout.splitlines() if line.split()[-1]!="missing"}

def retain(repo,canonical,slug,checkouts):
    refs={}
    for line in text(repo,"for-each-ref","--format=%(objectname) %(refname)",
                     "refs/heads","refs/tags","refs/stash","refs/retained").splitlines():
        sha1,name=line.split(maxsplit=1)
        refs[name.removeprefix("refs/")]=sha1
    for i,row in enumerate(checkouts):
        refs[f"checkout/{i}"]=row["head"]
    tokens=set(refs.values())
    missing=tokens-present(canonical,tokens)
    namespace=f"refs/retained/disk-cleanup-245/{slug}"
    if missing:
        exports={f"refs/retained/disk-cleanup-export/{oid}":oid for oid in sorted(missing)}
        g(repo,"update-ref","--stdin",input="".join(f"create {name} {oid}\n" for name,oid in exports.items()),text=True)
        try:
            fetch=[f"+{name}:{namespace}/objects/{oid}" for name,oid in exports.items()]
            out=g(canonical,"-c","protocol.file.allow=always","fetch","--no-tags","--no-recurse-submodules",
                  "--no-write-fetch-head","--no-auto-maintenance",str(repo),*fetch,
                  capture_output=True,text=True,timeout=120)
        finally:
            g(repo,"update-ref","--stdin",input="".join(f"delete {name} {oid}\n" for name,oid in exports.items()),text=True)
        (recovery/(slug+".fetch.log")).write_text(out.stdout+out.stderr)
    if present(canonical,tokens)!=tokens:
        raise ValueError("A source checkout or private ref is missing from the retained object store")
    commands="".join(f"update {namespace}/{name} {oid}\n" for name,oid in sorted(refs.items()))
    g(canonical,"update-ref","--stdin",input=commands,text=True)
    return {"namespace":namespace,"retained_refs":refs,"imported_object_tips":len(missing)}

def consumers():
    references={}
    for pattern in ("temp/*/*/.git/objects/info/alternates","temp/*/.git/objects/info/alternates",
                    "archive/*/*/.git/objects/info/alternates","archive/*/*/*/.git/objects/info/alternates",
                    "llvm/.git/objects/info/alternates"):
        for path in w.glob(pattern):
            if not path.resolve().is_relative_to(w) or protected_path(path) and not path.is_file():
                continue
            owner=path.parents[3]
            for line in path.read_text().splitlines():
                target=(path.parents[1]/line).resolve()
                references.setdefault(target,[]).append(owner)
    return references

def repository_plan(extra):
    if not (e/"remotes.json").exists():
        remote_check()
    use=consumers()
    audit=[]
    plan=[]
    busy=opened()
    mounted=mounts()
    stem="repository-provider" if extra==["temp/hq-review-104-20261116/repo"] else "repository-followon" if extra else "repository"
    audit_name=stem+"-audit.json"
    plan_name=stem+"-plan.json"
    for rel in extra or tuple("temp/"+x for x in old_names):
        repo=w/rel
        if not repo.exists(): continue
        row={"path":str(repo.relative_to(w))}
        try:
            if repo.resolve()!=repo or protected_path(repo) or not (repo/".git").is_dir():
                raise ValueError("Not an independent disposable checkout")
            if any(path==repo or path.is_relative_to(repo) for path in mounted+busy):
                raise ValueError("Checkout is mounted or open")
            origin=text(repo,"config","--get","remote.origin.url",check=False).strip()
            family="bolt-v4" if "github.com/lhmax2010/llvm-optimize" in origin else "llvm"
            canonical=w if family=="bolt-v4" else w/"llvm"
            if family=="llvm" and not (text(repo,"ls-tree","HEAD","llvm","packaging/llvm.spec")):
                raise ValueError("Could not identify the checkout as LLVM")
            registered=[Path(line[9:]) for line in text(repo,"worktree","list","--porcelain").splitlines()
                        if line.startswith("worktree ")]
            if any(x.resolve()!=x or not (x.is_relative_to(w/"temp") or x.is_relative_to(w/"archive")) or protected_path(x) or
                   any(d==x or d.is_relative_to(x) for d in mounted+busy) for x in registered):
                raise ValueError("A linked worktree is protected, mounted or open")
            provider=repo/".git/objects"
            surviving=[path for path in use.get(provider,[]) if path not in registered and path.exists()]
            if surviving:
                row["alternate_consumers"]=[str(path.relative_to(w)) for path in surviving]
                raise ValueError("Another checkout still uses this object store as an alternate")
            slug=re.sub(r"[^a-zA-Z0-9-]","-",rel)
            # Keep the current checkout and any unpushed patches locally.
            backups=[capture_checkout(path,f"{slug}-{i}") for i,path in enumerate(registered)]
            archived=retain(repo,canonical,slug,backups)
            rows=[plan_row(path,"remote reachable, checkout and local refs retained in canonical repository","old-clone")
                  for path in registered]
            if not rows or any(item is None for item in rows):
                raise ValueError("One checkout did not pass the deletion safety check")
            # Remove linked materializations before their object store.
            plan.extend(reversed(rows))
            row.update(status="eligible",family=family,checkout_recovery=backups,**archived)
        except (OSError,ValueError,sp.SubprocessError) as error:
            row.update(status="kept",reason=str(error))
            diagnostic=getattr(error,"stderr",None)
            if isinstance(diagnostic,str):
                row["git_error"]=diagnostic[-4000:]
        print(row["path"],row["status"],row.get("reason",""),flush=True)
        audit.append(row)
        put(e/audit_name,audit)
        put(e/plan_name,plan)
    print("repository plan",len(plan),sum(row["bytes"] for row in plan),flush=True)

if __name__=="__main__":
    repository_plan(sys.argv[1:])
