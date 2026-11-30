"""Execute the audited workspace cleanup in four layers."""
import hashlib
import json
from functools import lru_cache
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

from clean_support import A,B,W,allocated,checked,df,identity,log,mounts,open_paths,save,scope
import history_archive

HISTORIES=tuple(W/x for x in ("temp/arm-archive-stage1-c-newrepo-20261010","temp/hq-463c9a13",
 "temp/hybrid-link-20261015","temp/bolt-measurement-20260918","temp/review-20261102",
 "temp/release-debug-independence-20261013","archive/task142","archive/task146"))
PRESERVE_NAMES={'.git','evidence','results','rpms','srpms','g-profiles','ir-artifacts','logs','log','profiles',
 'proc','dev','sys','run','.ninja_log','.ninja_deps','cmakecache.txt','sources','specs','build.ninja','rules.ninja'}
EVIDENCE=re.compile(r'(?i)(\.rpm$|\.(?:profraw|profdata|fdata)(?:\.xz)?$|\.bundle$|\.log(?:[.-]|$)|\.(?:json|jsonl|csv|tsv|md|patch|diff|stdout|stderr)$|^(?:logs?|build\.conf|gbs\.conf)$|\.txt(?:\.gz)?$|^(?:receipt|manifest|evidence|provenance|sha256|status))')
TRUSTED_G4_RECEIPT=W/"archive/task160/run/G4/rpm-identities.json"
G4_RECIPE="ce627fa087233d9da415887222009155fe8b5029"
S1_SCOPE=W/"archive/task172/sudo-residuals.json"
POINTERS=(A,W/"archive/task157/llvm.git",W/"archive/task153/ps6-suggestions.git",
 W/"temp/hq-review-104-20261116/repo",W/"archive/task172/rebased-llvm.git",
 W/"archive/task160/run/G-profiles",W/"archive/task156/private",W/"archive/task166/C",
 W/"archive/task171",W/"temp/keep-baselines",B/"tools/skills/tizen-llvm-offline-profile")
OLD_KEEP=W/"archive/task149-clean/retention.tsv"
EXACT_RPM_SCOPE=W/"archive/task160/run/G4/gbs-driver/local/repos/tizen_base_toolchain_standard/x86_64"

@lru_cache
def preserve():
    paths=list(POINTERS)
    for line in OLD_KEEP.read_text().splitlines():
        fields=line.split("\t")
        if len(fields)>=2 and fields[1].startswith("/"):
            paths.append(Path(fields[1]))
    for meta in (W/"archive/task168/run/manifest.json",
                 W/"archive/task133-n-20261118/G-config/training.json"):
        try:
            value=json.loads(meta.read_text())
        except FileNotFoundError:
            continue
        paths.append(meta)
        def visit(v):
            if isinstance(v,dict):
                for val in v.values():
                    visit(val)
            elif isinstance(v,list):
                for val in v:
                    visit(val)
            elif isinstance(v,str) and v.startswith(str(W)+"/"):
                paths.append(Path(v))
        if meta.parent.name=="run":
            visit(value.get("inputs",[]))
        else:
            visit(value)
    paths.extend((W/"archive/task133-n-20261118/G-config",
                  W/"archive/task133-n-20261118/G-profiles",
                  W/"archive/task160/run/G-config",
                  W/"archive/task166/G-config",
                  W/"archive/task172/retained-llvm.git",
                  W/"archive/task156/corpus", W/"archive/task158",
                  W/"archive/task168/run/manifest.json"))
    return tuple(dict.fromkeys(paths))

def intersects(path,paths):
    return any(path.is_relative_to(x) or x.is_relative_to(path) for x in paths)

def is_evidence(path):
    name=path.name.lower()
    return name in PRESERVE_NAMES or name!='cmakelists.txt' and bool(EVIDENCE.search(name))

def inventory_rows(source=None):
    rows={}
    for l in (source or A/"inventory.tsv").read_text().splitlines():
        n,tab,path=l.partition("\t")
        if tab and n.isdigit() and path.startswith("/"):
            rows[Path(path)]=int(n)
    return rows

def ranked(rows):
    paths=preserve()
    top=[]
    for p,n in sorted(rows.items(),key=lambda row:row[1],reverse=True):
        if p in (W,B,W/"archive",W/"temp"):
            continue
        if p.is_relative_to(W):
            parts=p.relative_to(W).parts
            if len(parts)!=(2 if parts[0] in {"temp","archive"} else 1):
                continue
        elif not p.is_relative_to(B) or len(p.relative_to(B).parts)!=1:
            continue
        if intersects(p,paths) or p==W/".git":
            code,why="a","retained input, repository/history, or container of retained paths"
        elif p in HISTORIES:
            code,why="b","explicit historical directory; requires a verified lossless archive"
        elif p==W/"archive/task148":
            code,why="c","completed intermediate roots only; receipts and other contents retained"
        else:
            code,why="d","equivalence, usage or " + ("Git/evidence retention not proven" if p.is_dir() else "recovery not proven")
        top.append({"path":str(p),"bytes":n,"class":code,"basis":why})
        if len(top)==30:
            break
    return top

def classify_inventory():
    rows=inventory_rows()
    current={"top":ranked(rows),"workspace_bytes":{str(r):rows.get(r) for r in (W,B)},
             "complete_workspaces":W in rows and B in rows}
    if not current["complete_workspaces"]:
        old=W/"archive/task172/disk-inventory-before.tsv"
        current["last_full_reference"]={"path":str(old),"top":ranked(inventory_rows(old))}
    save("C-top30.json",current)
    return current

def build_targets():
    retained=preserve()
    known={Path(row["path"]) for row in json.loads(S1_SCOPE.read_text())}
    explicit=("task160/run/G4","task151/G4","task150/preview-1","task150/preview-2","task148/N2",
              "task148/G4","task148/resume/N2","task149-run/G4","task149-run/resume/G4",
              "task149-run/resume/N2","task153/standalone","task154/attempt-1","task144/b1-a1",
              "task145/b2-corrected-a1","task145/b2-first-a1","task162/A-retry")
    for rel in explicit:
        stage=W/"archive"/rel
        for suffix in ("gbs-root/local/BUILD-ROOTS","gbs-driver/local/BUILD-ROOTS"):
            local=stage/suffix
            if not local.is_dir() or local.is_symlink():
                continue
            for p in sorted(local.glob("scratch.*")):
                # Preserve installed roots that still provide toolchain inputs.
                if rel in ("task153/standalone","task154/attempt-1","task162/A-retry"):
                    for name in ("BUILD","BUILDROOT"):
                        q=p/"home/abuild/rpmbuild"/name
                        if q.exists():
                            known.add(q)
                elif p not in known:
                    for name in ("BUILD","BUILDROOT"):
                        q=p/"home/abuild/rpmbuild"/name
                        if q.exists():
                            known.add(q)
        d=stage/"tmp"
        if d.is_dir() and (stage/"gbs.conf").is_file():
            known.add(d)
    selected=[]
    initial=known.copy()
    for p in sorted(known,key=lambda p:(len(p.parts),str(p))):
        if p.exists() and not intersects(p,retained) and not any(p.is_relative_to(q) for q in selected):
            selected.append(p)
    return selected,initial

def prune(path,device,opens,points,records):
    uid=os.getuid()
    counts={"files":0,"directories":0,"allocated_bytes_removed":0,"root_files":0,"root_bytes_estimate":0}
    def visit(p,is_root=False):
        if p in opens or p in points or is_evidence(p):
            return
        try:
            s=p.lstat()
            if s.st_dev!=device:
                return
            is_dir=stat.S_ISDIR(s.st_mode)
            if is_dir:
                with os.scandir(p) as directory:
                    entries={entry.name for entry in directory}
                if ".git" in entries:
                    return
                for name in entries:
                    visit(p/name)
            elif not (stat.S_ISREG(s.st_mode) or stat.S_ISLNK(s.st_mode)):
                return
            if s.st_uid==0:
                if not is_dir:
                    counts["root_files"]+=1
                    if s.st_nlink==1:
                        counts["root_bytes_estimate"]+=s.st_blocks*512
                return
            if s.st_uid!=uid:
                return
            if is_dir:
                try:
                    p.rmdir()
                except OSError:
                    return
                counts["directories"]+=1
            else:
                p.unlink()
                counts["files"]+=1
            if is_dir or s.st_nlink==1:
                counts["allocated_bytes_removed"]+=s.st_blocks*512
        except OSError as err:
            if len(records)<20:
                records.append(str(err))
    visit(path,True)
    return counts

def exact_rpm(path,sha,size,opens,points,source):
    checked(path,opens,points)
    row=identity(path)
    if row["sha256"]!=sha or row["bytes"]!=size:
        raise ValueError("RPM identity differs from receipt")
    row["rebuild"]=source
    log("C-rpm-verified.jsonl",row)
    checked(path,opens,mounts())
    recent=subprocess.run(["/usr/bin/lsof","-nP","-Fn","--",str(path)],
                          capture_output=True,text=True,timeout=45)
    if recent.returncode!=1 or recent.stdout or recent.stderr:
        raise ValueError("RPM opened or exact lsof check inconclusive: "+recent.stderr.strip())
    p=path.lstat()
    if (p.st_dev,p.st_ino)!=(row["device"],row["inode"]):
        raise ValueError("RPM changed after verification")
    path.unlink()
    return {**row,"result":"DELETED"}

def redundant_qb_compilers():
    variants=json.loads((W/"archive/task166/C/variants.json").read_text())
    candidates=[
        ("V1","QB 1232863 x86_64",variants["V1"]["source_rpm"],
         W/"temp/keep-baselines/qb-1232862-1232863/1232863/x86_64/rpms"),
        ("V2","QB 1240309 x86_64",variants["V2"]["runtime_rpms"][0],
         W/"temp/keep-baselines/qb-1240309/x86_64"),
    ]
    for name,label,receipt,directory in candidates:
        path=Path(receipt["path"])
        try:
            if path.parent!=directory or not path.name.startswith("clang-22.1.8-"):
                raise ValueError("Unexpected T package from variant receipt")
            row=identity(path)
            if (row["bytes"],row["sha256"])!=(receipt["bytes"],receipt["sha256"]):
                raise ValueError("RPM did not match recorded identity")
            compiler=Path(variants[name]["clang"])
            installed=identity(compiler)
            if installed["sha256"]!=variants[name]["sha256"]:
                raise ValueError("Private compiler differs from its recorded identity")
            with subprocess.Popen(["/usr/bin/rpm2cpio",str(path)],stdout=subprocess.PIPE) as packed:
                with subprocess.Popen(["/usr/bin/cpio","--quiet","-i","--to-stdout","./usr/bin/clang-22"],
                                      stdin=packed.stdout, stdout=subprocess.PIPE) as extracted:
                    packed.stdout.close()
                    sha=hashlib.sha256()
                    size=0
                    for chunk in iter(lambda:extracted.stdout.read(1024*1024),b""):
                        sha.update(chunk)
                        size+=len(chunk)
                    if extracted.wait()!=0 or packed.wait()!=0:
                        raise ValueError("Could not verify RPM extraction")
            if (sha.hexdigest(),size)!=(installed["sha256"],installed["bytes"]):
                raise ValueError("Extracted clang does not match the retained private copy")
            removed=exact_rpm(path,receipt["sha256"],receipt["bytes"],open_paths(),mounts(),label)
            result={**removed,"retained_private_compiler":installed}
        except FileNotFoundError:
            result={"path":str(path),"result":"ABSENT"}
        except (OSError,ValueError,subprocess.SubprocessError) as err:
            result={"path":str(path),"result":"RETAINED","reason":str(err)}
        log("C-layer1-progress.jsonl",result)
        yield result

def layer1():
    before=df()
    paths,all_roots=build_targets()
    opens,points=open_paths(),mounts()
    results=[]
    roots=[]
    for path in paths:
        skips=[]
        try:
            info=checked(path,open_paths(),mounts())
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError("Build root is not a real directory")
            row=prune(path,info.st_dev,opens,points,skips)
            if path.exists() and (info.st_uid==0 or row["root_files"] or skips):
                roots.append({"path":str(path),"uid":info.st_uid,"device":info.st_dev,"inode":info.st_ino,
                              "estimated_bytes":row["root_bytes_estimate"],"unreadable_sample":skips,
                              "basis":"finished or interrupted stage; recorded outputs and evidence retained"})
            result={"path":str(path),**row,"df":df(),"reason":"completed build root or tmpdir","skips":skips}
        except (OSError,ValueError) as err:
            result={"path":str(path),"result":"RETAINED","reason":str(err)}
        results.append(result)
        log("C-layer1-progress.jsonl",result)
        print("C1",path,result.get("allocated_bytes_removed",0),flush=True)
    # Changes to a scope are never inferred from a missing subtree.
    for old in json.loads(S1_SCOPE.read_text()):
        p=Path(old["path"])
        if not p.exists() or not p.is_dir() or intersects(p,preserve()) or any(p.is_relative_to(Path(r["path"])) for r in roots):
            continue
        try:
            s=checked(p,opens,points)
            if (s.st_dev,s.st_ino)!=(old["device"],old["inode"]):
                raise ValueError("Prior root has changed identity")
            roots.append({"path":str(p),"uid":s.st_uid,"device":s.st_dev,"inode":s.st_ino,
                          "estimated_bytes":0,"basis":"task 172 retained build root"})
        except (OSError,ValueError) as err:
            log("C-layer1-progress.jsonl",{"path":str(p),"result":"RETAINED","reason":str(err)})
    save("C-sudo-manifest.json",roots)
    qb=list(redundant_qb_compilers())
    after=df()
    return {"before":before,"after":after,"targets":results,"qb_rpms":qb,
            "qb_rpm_decision":"Only identified T compiler RPMs enter this check. Base-Dev artifacts remain reserved for D."}

def redundant_b1_elfs():
    audit=W/"archive/task144/b1-audit"
    receipts=json.loads((audit/"evidence/rpms.json").read_text())
    recipe="C2 5e58d65678e2d936b28eb4458bbd73a51abe5e06"
    for pkg in json.loads((audit/"rpm-package-comparison.json").read_text()):
        name,arch=pkg["rpm"]
        candidates=[e for e in pkg["changes"] if e["after"] is not None
                    and stat.S_ISREG(e["after"]["mode"])
                    and e["after"]["bytes"]>=64*2**20 and not e["path"].endswith(".a")]
        if not candidates:
            continue
        source=next((r for r in receipts if Path(r["path"]).name.startswith(name+"-22.1.8-")
                     and Path(r["path"]).name.endswith("."+arch+".rpm")),None)
        if source is None:
            continue
        try:
            archive=Path(source["path"])
            packet=identity(archive)
            if (packet["bytes"],packet["sha256"])!=(source["bytes"],source["sha256"]):
                raise ValueError("B1 source RPM no longer matches its identity")
            members=subprocess.check_output(["/usr/bin/rpm","-qpl",str(archive)],text=True,
                                            timeout=90).splitlines()
        except (OSError,ValueError,subprocess.SubprocessError) as err:
            yield {"path":source["path"],"result":"RETAINED","reason":str(err)}
            continue
        for c in candidates:
            member=Path(c["path"])
            path=audit/"comparison/new"/(name+"-"+arch)/member.relative_to("/")
            try:
                if not member.is_absolute() or ".." in member.parts or c["path"] not in members:
                    raise ValueError("Path not found in the preserved package")
                checked(path,open_paths(),mounts())
                row=identity(path)
                with path.open("rb") as f:
                    if f.read(4)!=b"\x7fELF":
                        raise ValueError("Payload is not an ELF copy")
                if (row["bytes"],row["sha256"])!=(c["after"]["bytes"],c["after"]["sha256"]):
                    raise ValueError("Extracted copy differs from the B1 audit")
                row.update(rebuild=recipe,rpm=packet,member=c["path"])
                log("C-B1-verified.jsonl",row)
                s=checked(path,open_paths(),mounts())
                if (s.st_dev,s.st_ino)!=(row["device"],row["inode"]):
                    raise ValueError("ELF copy changed after verification")
                path.unlink()
                row["result"]="DELETED"
            except FileNotFoundError:
                row={"path":str(path),"result":"ABSENT"}
            except (OSError,ValueError,subprocess.SubprocessError) as err:
                row={"path":str(path),"result":"RETAINED","reason":str(err)}
            log("C-B1-results.jsonl",row)
            yield row

def layer2():
    results=[]
    before=df()
    history_archive.STORE.mkdir(exist_ok=True)
    (A/"work").mkdir(exist_ok=True)
    for path in HISTORIES:
        try:
            if not path.exists():
                row={"path":str(path),"result":"ABSENT"}
            elif intersects(path,preserve()):
                row={"path":str(path),"result":"RETAINED","reason":"intersects the protected input register"}
            else:
                data=history_archive.archive_history(path)
                row={**data,"result":"ARCHIVED_AND_DELETED"}
        except (OSError,ValueError,subprocess.SubprocessError) as err:
            row={"path":str(path),"result":"RETAINED","reason":str(err)}
        results.append(row)
        log("C-layer2-progress.jsonl",row)
        print("C2",path,row["result"],row.get("reason",""),flush=True)
    duplicate_elfs=list(redundant_b1_elfs())
    return {"before":before,"after":df(),"targets":results,"duplicate_elfs":duplicate_elfs}

def layer3():
    before=df()
    opens,points=open_paths(),mounts()
    results=[]
    for receipt in json.loads(TRUSTED_G4_RECEIPT.read_text()):
        path=Path(receipt["path"])
        if path.parent not in (EXACT_RPM_SCOPE/"RPMS",EXACT_RPM_SCOPE/"SRPMS"):
            row={"path":str(path),"result":"RETAINED","reason":"RPM outside the shipped x86_64 directory"}
        else:
            try:
                row=exact_rpm(path,receipt["sha256"],receipt["bytes"],opens,points,"local T G4 " + G4_RECIPE)
            except FileNotFoundError:
                row={"path":str(path),"result":"ABSENT"}
            except (OSError,ValueError) as err:
                row={"path":str(path),"result":"RETAINED","reason":str(err)}
        results.append(row)
        log("C-layer3-progress.jsonl",row)
    return {"before":before,"after":df(),"targets":results,
            "keep_baselines":"Retain historical project-attribution inputs and D comparison RPMs. Unverified remainder stays."}

def layer4():
    before=df()
    env={**os.environ,"GIT_TERMINAL_PROMPT":"0","GIT_OPTIONAL_LOCKS":"0"}
    def run(*args):
        return subprocess.run(["/usr/bin/git","-C",str(W),*args],capture_output=True,text=True,env=env,timeout=90)
    common=[subprocess.check_output(["/usr/bin/git","-C",str(root),"rev-parse","--path-format=absolute","--git-common-dir"],text=True).strip() for root in (W,B)]
    gitdir=Path(common[0])
    if len(set(common))!=1 or gitdir!=W/".git":
        raise ValueError("Git storage differs from expected common directory")
    listing=run("for-each-ref","--format=%(refname)%09%(objectname)","refs/heads")
    listing.check_returncode()
    local=listing.stdout
    remote=run("ls-remote","--heads","origin")
    l={n:s for n,s in (row.split("\t") for row in local.splitlines())}
    r={n:s for s,n in (row.split("\t") for row in remote.stdout.splitlines())}
    unverified=[{"ref":n,"local":s,"remote":r.get(n)} for n,s in l.items() if r.get(n)!=s]
    result={"before":before,"after":df(),"common_store":str(gitdir),"local_heads":l,
            "live_remote_heads":r,"remote_stderr":remote.stderr,"branch_mismatches":unverified}
    if remote.returncode or unverified:
        return {**result,"result":"SKIPPED","reason":"not every local branch tip is verified as pushed under its branch ref"}
    checked(gitdir,open_paths(),mounts())
    call=run("gc","--prune=now")
    return {**result,"after":df(),"result":"PASS" if call.returncode==0 else "FAIL","stderr":call.stderr}

def run():
    classify_inventory()
    for i,func in enumerate((layer1,layer2,layer3,layer4),1):
        file=f"C-layer{i}.json"
        if (A/file).exists():
            continue
        try:
            start=df()
            out=func()
        except (ValueError,OSError,subprocess.SubprocessError) as err:
            out={"before":start,"after":df(),"result":"STOP","reason":str(err)}
        if i==1 and not (A/"C-sudo-manifest.json").exists():
            save("C-sudo-manifest.json",[])
        out["df_delta"]=out["after"]["available"]-out["before"]["available"]
        save(file,out)
        print(f"LAYER {i} saved df_delta={out['df_delta']}",flush=True)

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="inventory":
        classify_inventory()
    else:
        run()
