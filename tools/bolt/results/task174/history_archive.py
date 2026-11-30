"""Archive history only after checking the extracted contents and Git objects."""
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile

from clean_support import A,W,allocated,checked,df,identity,log,mounts,open_paths,scope

STORE=A/"recovery"
GIT="/usr/bin/git"
ENV={**os.environ,"GIT_OPTIONAL_LOCKS":"0","GIT_TERMINAL_PROMPT":"0",
     "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
     "TMPDIR":str(A/"work")}

def git(repo,*args):
    r=subprocess.run([GIT,"-C",str(repo),"-c","pack.threads=1","-c","pack.windowMemory=64m",
                      *args],capture_output=True,text=True,env=ENV,timeout=3600,check=True)
    return r.stdout, r.stderr

def refs(repo):
    out,_=git(repo,"for-each-ref","--format=%(refname)%09%(objectname)")
    return dict(row.split("\t") for row in out.splitlines())

def original_objects(repo):
    out,_=git(repo,"cat-file","--batch-all-objects","--batch-check=%(objectname)")
    return set(out.splitlines())

def bundle(repo,objects,dest):
    if (objects/"info/alternates").exists():
        raise ValueError(f"Dependent Git alternate: {objects}")
    if (objects.parent/"shallow").exists():
        raise ValueError(f"Shallow repository: {repo}")
    old=refs(repo)
    fsck,errors=git(repo,"fsck","--full","--unreachable","--no-reflogs")
    lost={m[1] for line in fsck.splitlines()
          if (m:=re.fullmatch(r"(?:unreachable|dangling) (?:commit|tag) ([a-f0-9]{40,64})",line))}
    sha,_=git(repo,"rev-parse","HEAD")
    if sha.strip() not in old.values():
        lost.add(sha.strip())
    extra={f"refs/lost/{sha}":sha for sha in sorted(lost)}
    if not old and not extra or extra.keys() & old.keys():
        raise ValueError(f"Missing refs or conflicting lost namespace: {repo}")
    combined=old|extra
    with tempfile.TemporaryDirectory(dir=A/"work",prefix="bundle-verify-") as td:
        scratch=Path(td)
        stage=scratch/"staging"
        stage.mkdir()
        git(stage,"init","--bare","--quiet")
        (stage/"objects/info/alternates").write_text(str(objects)+"\n")
        updates="".join(f"create {n} {v}\n" for n,v in sorted(combined.items()))
        subprocess.run([GIT,"-C",str(stage),"update-ref","--stdin"],
                       input=updates,env=ENV,text=True,check=True)
        git(stage,"bundle","create",str(dest),*sorted(combined))
        verify=git(repo,"bundle","verify",str(dest))
        listing,_=git(stage,"bundle","list-heads",str(dest))
        if {ref:sha for sha,ref in (line.split(" ",1) for line in listing.splitlines())}!=combined:
            raise ValueError(f"Bundle heads differ: {repo}")
        clone=scratch/"clone"
        git(scratch,"clone","--quiet","--mirror","--",str(dest),str(clone))
        if refs(clone)!=combined:
            raise ValueError(f"Cloned refs differ: {repo}")
        missing=sorted(original_objects(repo)-original_objects(clone))
        if missing:
            raise ValueError(f"{len(missing)} standalone objects outside refs in {repo}: {missing[:10]}")
    if refs(repo)!=old:
        raise ValueError(f"Source refs changed: {repo}")
    return {"repository":str(repo),"objects_path":str(objects),"refs":old,"lost_refs":extra,
            "sha256":identity(dest)["sha256"],"archive":str(dest),"bytes":dest.stat().st_size,
            "cloned_refs_match":True,"verify":''.join(verify),"fsck_stderr":errors}

def walk_tree(root,dev,excluded):
    def fail(e):
        raise e
    for d,dirs,files in os.walk(root,topdown=True,followlinks=False,onerror=fail):
        d=Path(d)
        for name in sorted(dirs+files):
            p=d/name
            s=p.lstat()
            if p in excluded:
                dirs.remove(name)
                continue
            if s.st_dev!=dev:
                raise ValueError(f"Cross-device member: {p}")
            if not any(test(s.st_mode) for test in (stat.S_ISREG,stat.S_ISDIR,stat.S_ISLNK)):
                raise ValueError(f"Special file not covered by this archive: {p}")
            if not os.access(p.parent,os.W_OK|os.X_OK):
                raise PermissionError(f"Parent prohibits removal: {p.parent}")
            yield p,s

def archive_tar(root,target,dev,excluded):
    expected={}
    with tarfile.open(target,"w:xz",preset=0,format=tarfile.PAX_FORMAT,dereference=False) as tar:
        for path,entry in walk_tree(root,dev,excluded):
            rel=path.relative_to(root).as_posix()
            expected[rel]=(entry.st_mode,entry.st_uid,entry.st_gid,entry.st_size,entry.st_mtime_ns)
            tar.add(path,arcname=rel,recursive=False)
    present=set()
    totals={"files":0,"file_bytes":0,"links":0,"directories":0}
    with tarfile.open(target,"r|xz") as tar:
        for row in tar:
            if row.name not in expected or row.name in present:
                raise ValueError(f"Archive contains an unexpected member: {row.name}")
            present.add(row.name)
            path=root/row.name
            s=path.lstat()
            mode,uid,gid,size,mtime=expected[row.name]
            if (s.st_mode,s.st_uid,s.st_gid,s.st_size,s.st_mtime_ns)!=(mode,uid,gid,size,mtime):
                raise ValueError(f"Source member changed: {path}")
            if (row.mode,row.uid,row.gid)!=(stat.S_IMODE(mode),uid,gid):
                raise ValueError(f"Mode or owner differs: {path}")
            if row.issym():
                if row.linkname!=os.readlink(path):
                    raise ValueError(f"Symbolic link differs: {path}")
                totals["links"]+=1
            elif row.islnk():
                if row.linkname not in present or path.stat().st_ino!=(root/row.linkname).lstat().st_ino:
                    raise ValueError(f"Hardlink differs: {path}")
                totals["files"]+=1
                totals["file_bytes"]+=size
            elif row.isfile():
                if row.size!=size:
                    raise ValueError(f"Size differs after decompression: {path}")
                with tar.extractfile(row) as archived, path.open("rb") as source:
                    if hashlib.file_digest(archived,"sha256").digest()!=hashlib.file_digest(source,"sha256").digest():
                        raise ValueError(f"Data differ after decompression: {path}")
                totals["files"]+=1
                totals["file_bytes"]+=size
            elif row.isdir():
                totals["directories"]+=1
            else:
                raise ValueError(f"Unexpected archive member type: {path}")
    if set(expected)!=present or set(expected)!={p.relative_to(root).as_posix() for p,_ in walk_tree(root,dev,excluded)}:
        raise ValueError(f"Archive member set differs: {root}")
    blob=identity(target)
    return {"archive":str(target),"bytes":blob["bytes"],"sha256":blob["sha256"],**totals}

def repos_in(root,dev):
    repos=[]
    for d,dirs,files in os.walk(root,topdown=True,followlinks=False):
        p=Path(d)
        dirs[:]=[n for n in dirs if not (p/n).is_symlink() and (p/n).lstat().st_dev==dev]
        if ".git" in files:
            raise ValueError(f"Linked Git worktree: {p}")
        if ".git" in dirs:
            repos.append((p,p/".git/objects"))
            dirs.remove(".git")
        elif {"objects","refs"}<=set(dirs) and "HEAD" in files:
            repos.append((p,p/"objects"))
            dirs[:]=[]
    return repos

def archive_history(root):
    info=checked(root,open_paths(),mounts())
    if not stat.S_ISDIR(info.st_mode) or root.resolve(strict=True)!=root:
        raise ValueError(f"History root is not a real directory: {root}")
    bases=[Path(item.split("\t")[1]) for item in (W/"archive/task149-clean/retention.tsv").read_text().splitlines()
           if "\t" in item and item.split("\t")[1].startswith("/")]
    if any(root.is_relative_to(p) or p.is_relative_to(root) for p in bases):
        raise ValueError(f"Intersects the retained input register: {root}")
    repo_objects=set()
    dest=STORE/root.relative_to(W)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.mkdir(exist_ok=False)
    deletion_started=False
    try:
        rows=[]
        before=allocated(root)
        if df()["available"] < 2*before+15*2**30:
            raise ValueError(f"Insufficient space for a verification clone and retention: {root}")
        for path, member in walk_tree(root,info.st_dev,set()):
            if os.listxattr(path,follow_symlinks=False):
                raise ValueError(f"Extended attributes require a different archive format: {path}")
        for i,(repo,objects) in enumerate(repos_in(root,info.st_dev),1):
            scope(objects)
            if objects.resolve(strict=True)!=objects:
                raise ValueError(f"Aliased object directory: {objects}")
            worktree,_=git(repo,"worktree","list","--porcelain")
            if sum(row.startswith("worktree ") for row in worktree.splitlines())!=1:
                raise ValueError(f"Multiple Git worktrees: {repo}")
            rows.append(bundle(repo,objects,dest/f"objects-{i:02d}.bundle"))
            repo_objects.add(objects)
        tar=archive_tar(root,dest/"files.tar.xz",info.st_dev,repo_objects)
        data={"path":str(root),"before_allocated":before,"bundles":rows,"tar":tar,
              "net_allocated_estimate":before-allocated(dest),"df_before_delete":df(),
              "root_metadata":{"mode":stat.S_IMODE(info.st_mode),"uid":info.st_uid,
                               "gid":info.st_gid,"mtime_ns":info.st_mtime_ns}}
        if data["net_allocated_estimate"]<=0:
            raise ValueError(f"Verified archive needs at least as much space as source: {root}")
        last=checked(root,open_paths(),mounts())
        if (last.st_dev,last.st_ino)!=(info.st_dev,info.st_ino):
            raise ValueError(f"Source directory identity changed: {root}")
        for r in rows:
            old=refs(Path(r["repository"]))
            if old!=r["refs"]:
                raise ValueError(f"Source refs changed: {r['repository']}")
        # Validate both bundled object paths and non-Git files before deletion.
        list(walk_tree(root,info.st_dev,set()))
        log("archive-verified.jsonl",data)
        deletion_started=True
        shutil.rmtree(root)
        data["df_after_delete"]=df()
        return data
    except (OSError,ValueError,subprocess.SubprocessError):
        if not deletion_started:
            try:
                checked(dest,open_paths(),mounts())
                shutil.rmtree(dest)
            except (OSError,ValueError,subprocess.SubprocessError) as e:
                log("C-archive-discard-failure.jsonl",{"path":str(dest),"reason":str(e)})
        raise
