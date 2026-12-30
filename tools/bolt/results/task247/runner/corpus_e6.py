"""Recover held-out and training TUs from ranked packages without building packages."""
from collections import defaultdict
from functools import lru_cache
import gzip
import hashlib
import math
from pathlib import Path, PurePosixPath
import posixpath
import re
import shlex
import shutil
import subprocess as sp
import time
from urllib.parse import urljoin
from urllib.request import urlopen
import xml.etree.ElementTree as ET

from shared import free, load, phases, root, run, save, sha, work
from workload import overview, prefix, worker_log

evidence=phases[244]
sandbox=work/"e6-preparation"
inputs=work/"e6-inputs"
reference=root/"archive/task237/local/sysroot"
deadline=time.monotonic()+21600
initial_free=free()
space=60_000_000_000
base_flags=("CC","CXX","CFLAGS","CXXFLAGS","LDFLAGS","PKG_CONFIG_PATH")

def check_bound():
    if time.monotonic()>=deadline:
        raise ValueError("E6 preprocessing reached the six-hour limit")
    if initial_free-free()>=space:
        raise ValueError("E6 preprocessing reached the 60-GB allocation limit")

def guarded(*argv, **kwargs):
    with sp.Popen([str(arg) for arg in argv],start_new_session=True,**kwargs) as proc:
        try:
            while True:
                check_bound()
                try:
                    status=proc.wait(timeout=5)
                    break
                except sp.TimeoutExpired:
                    pass
        except BaseException:
            import os,signal
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise
        if status:
            raise sp.CalledProcessError(status,argv)

def captured(argv,log):
    with log.open("wb") as stream:
        guarded(*argv,stdout=stream,stderr=sp.STDOUT)
    return log.read_text(errors="replace")

def buffer(url,limit):
    result=bytearray()
    with urlopen(url,timeout=20) as response:
        while chunk:=response.read(min(1024**2,limit-len(result)+1)):
            check_bound()
            result.extend(chunk)
            if len(result)>limit:
                raise ValueError(f"Download exceeded size bound: {url}")
    return bytes(result)

def fetch(path,url,expected,length):
    if path.exists():
        if sha(path)!=expected:
            raise ValueError(f"Cached RPM SHA256 differs: {path.name}")
        return
    temp=path.with_suffix(".partial")
    try:
        with urlopen(url,timeout=20) as response,temp.open("wb") as out:
            total=0
            while data:=response.read(1024**2):
                check_bound()
                total+=len(data)
                if total>length:
                    raise ValueError(f"RPM exceeded published byte count: {path.name}")
                out.write(data)
        if temp.stat().st_size!=length or sha(temp)!=expected:
            raise ValueError(f"RPM digest or size differs: {path.name}")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)

@lru_cache(maxsize=4)
def repository(base):
    base=base.replace("http://","https://",1).rstrip("/")+"/repos/standard/packages/"
    index=ET.fromstring(buffer(base+"repodata/repomd.xml",5*1024**2))
    root_elem=next(row for row in index if row.get("type")=="primary")
    path=urljoin(base,root_elem.find("{*}location").get("href"))
    compressed=buffer(path,64*1024**2)
    expected=root_elem.findtext("{*}checksum")
    if hashlib.sha256(compressed).hexdigest()!=expected:
        raise ValueError(f"RPM primary metadata checksum mismatch: {path}")
    entries={}
    for row in ET.fromstring(gzip.decompress(compressed)):
        if row.findtext("{*}arch") not in ("x86_64","noarch"):
            continue
        ver=row.find("{*}version")
        key=row.findtext("{*}name")+"-"+ver.get("ver")+"-"+ver.get("rel")
        entries[key]=(urljoin(base,row.find("{*}location").get("href")),
                      row.findtext("{*}checksum"),int(row.find("{*}size").get("package")))
    return entries

def installed(log):
    return sorted(set(re.findall(r"^\[\s*\d+s\]\s+\[\d+/\d+\]\s+(?:cumulate|keeping)\s+([^\s]+)\s*$",log,re.M)))

def exact_root(run_dir,log,number):
    target=run_dir/"root"
    if not target.exists():
        guarded("cp","-a","--reflink=auto",reference,target)
    wanted=installed(log)
    if not wanted:
        raise ValueError("No recorded RPM dependency inventory")
    meta=overview(number)
    available={}
    errors={}
    for name in ("Download_URL","Base URL","Profile URL"):
        url=meta[name]
        try:
            for key,value in repository(url).items():
                available.setdefault(key,value)
        except (OSError,ValueError,StopIteration):
            errors[name]=url
    baseline=load(reference.parent/"rpm-plan.json")["exact"]
    already={label+"-"+value["nevr"] for label,value in baseline.items()}
    archive=run_dir/"rpms"
    archive.mkdir(exist_ok=True)
    installed_rows=[]
    missing=[]
    for package in wanted:
        if package in already:
            installed_rows.append({"nevr":package,"source":"existing frozen Base-Dev root"})
            continue
        if package not in available:
            missing.append(package)
            continue
        # Use only exact RPM identities recorded by the worker. Keep the
        # existing build-root executables when only unrelated packages differ.
        package_name=package.rsplit("-",2)[0]
        selected=(package_name.endswith(("-devel","-headers","-tools")) or
                  package_name in {"cmake","ninja","pkg-config","protoc","protobuf-compiler",
                                   "clang","llvm","libclang","libllvm","eigen","dotnet-sdk","dotnet-runtime"})
        if not selected:
            continue
        url,digest,size=available[package]
        rpm=archive/(package+".rpm")
        fetch(rpm,url,digest,size)
        rpm_log=run_dir/"rpm-extract.log"
        with rpm_log.open("ab") as diagnostics,sp.Popen(["rpm2cpio",rpm],stdout=sp.PIPE) as data:
            try:
                guarded("bwrap","--unshare-net","--die-with-parent","--ro-bind","/","/",
                        "--bind",target,"/payload","--tmpfs","/tmp","--chdir","/payload","--",
                        "/usr/bin/cpio","-idm","--quiet","--no-absolute-filenames","--no-preserve-owner",
                        "--unconditional",stdin=data.stdout,stdout=diagnostics,stderr=diagnostics)
            finally:
                data.stdout.close()
            if data.wait():
                raise RuntimeError(f"Could not extract exact RPM {package}")
        installed_rows.append({"nevr":package,"url":url,"sha256":digest})
    save(run_dir/"root-receipt.json",{"wanted":wanted,"observed_or_extracted":installed_rows,
                                       "missing_exact":missing,"repository_errors":errors})
    return target

def source_checkout(run_dir,project,revision):
    tree=run_dir/"source"
    if not (tree/".git").is_dir():
        tree.mkdir(exist_ok=True)
        guarded("git","-C",tree,"init","-q")
    url="ssh://lhmax2025@review.tizen.org:29418/"+project
    command=["env","GIT_TERMINAL_PROMPT=0","GIT_SSH_COMMAND=ssh -o BatchMode=yes -o ConnectTimeout=15",
             "git","-c","gc.auto=0","-c","maintenance.auto=false","-C",tree]
    def have_commit():
        return sp.run([*command,"cat-file","-e",revision+"^{commit}"],
                      stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode==0

    origin="local-object"
    if not have_commit():
        listed=captured([*command,"ls-remote",url,"refs/heads/*","refs/tags/*"],
                        run_dir/"git-refs.log")
        refs=[row.split() for row in listed.splitlines() if len(row.split())==2]
        exact=next((name.removesuffix("^{}") for commit,name in refs if commit==revision),None)
        source_ref=exact or revision
        try:
            captured([*command,"fetch","--no-tags","--depth=1",url,source_ref],run_dir/"git-fetch.log")
            origin=source_ref
        except sp.CalledProcessError:
            if exact:
                raise
        pinned={name for _,name in refs}
        if not have_commit():
            branches=[name for name in ("refs/heads/tizen","refs/heads/tizen_base",
                                        "refs/heads/tizen_unified","refs/heads/main",
                                        "refs/heads/master") if name in pinned]
            for i,ref in enumerate(branches):
                for depth in (64,256,1024):
                    try:
                        captured([*command,"fetch","--no-tags",f"--depth={depth}",url,ref],
                                 run_dir/f"git-branch-{i}-{depth}.log")
                    except sp.CalledProcessError:
                        break
                    if have_commit():
                        origin=ref
                        break
                if have_commit():
                    break
        if not have_commit():
            raise ValueError(f"Authenticated Gerrit fetch did not supply {project}@{revision}")
    guarded(*command,"checkout","--detach",revision)
    if run(*command,"rev-parse","HEAD",capture_output=True,text=True).stdout.strip()!=revision:
        raise ValueError(f"Source identity mismatch for {project}")
    save(evidence/f"{run_dir.name}-source.json",
         {"project":project,"revision":revision,"transport":"Gerrit SSH","fetched":origin})
    return tree

def location(text,package):
    pattern=re.compile(r"/home/abuild/rpmbuild/BUILD/"+re.escape(package)+r"-[^/\s'\"]+")
    match=pattern.search(text)
    if match:
        return match[0]
    raise ValueError(f"No frozen build path for {package}")

def commands(text,mount):
    cwd=mount
    positions=[]
    cxx_flags={}
    cfg=[]
    for raw in text.splitlines():
        stamp=prefix.match(raw)
        if not stamp:
            continue
        body=stamp[2].strip()
        if body.startswith("+ "):
            try:
                shell=shlex.split(body[2:])
            except ValueError:
                continue
            if not shell:
                continue
            if shell[0] in ("cd","pushd") and len(shell)==2:
                candidate=posixpath.normpath(posixpath.join(cwd,shell[1]))
                if candidate.startswith("/"):
                    cwd=candidate
            for arg in shell[1:] if shell[0]=="export" else shell[:1]:
                key,sep,value=arg.partition("=")
                if sep and key in base_flags:
                    cxx_flags[key]=value
            if shell[0].endswith("cmake") and len(shell)>1 and not shell[1].startswith(("--build","--install","--version","--help")) and cwd.startswith(mount):
                cfg.append((cwd,shell,dict(cxx_flags)))
        if "Invoking " in body and "/eng/native/gen-buildsys.sh" in body:
            try:
                shell=shlex.split(body.split("Invoking ",1)[1])
            except ValueError:
                continue
            if len(shell)>2 and shell[0].startswith(mount) and shell[2].startswith(mount):
                cfg.append((mount,shell,dict(cxx_flags)))
        if " -c " not in body:
            continue
        body=re.sub(r"^\[\d+/\d+\]\s+","",body).removeprefix("+ ").strip()
        try:
            line=shlex.split(body)
        except ValueError:
            continue
        if not line:
            continue
        current=cwd if cwd.startswith(mount) else mount
        if len(line)>=4 and line[0]=="cd" and line[2]=="&&":
            current=posixpath.normpath(posixpath.join(current,line[1]))
            line=line[3:]
        if len(line)>=4 and line[0].endswith("cmake") and line[1:3]==["-E","env"]:
            # Only accept actual compile argv with a direct Clang driver below.
            continue
        if not re.fullmatch(r"(?:[\w.+-]+-)?clang(?:\+\+)?(?:-\d+)?",PurePosixPath(line[0]).name):
            continue
        if "--" in line or any(token in line for token in ("&&","||",";","|",">","<")):
            continue
        inputs_seen=[x for x in line[1:] if re.search(r"\.(?:c|cc|cpp|cxx|C)$",x) and not x.startswith("-")]
        if len(inputs_seen)!=1:
            continue
        source=posixpath.normpath(posixpath.join(current,inputs_seen[0]))
        if source.startswith(mount+"/"):
            positions.append({"cwd":current,"source":source,"argv":line})
    return positions,cfg

def normalized(argv,source,cwd):
    discard={"-o","-MF","-MT","-MQ","-MJ","--serialize-diagnostics"}
    clean=[]
    skip=False
    for word in argv[1:]:
        if skip:
            skip=False
        elif word in discard:
            skip=True
        elif (word in ("-c","-MMD","-MD","-MP") or word.startswith(("-fdiagnostics-color","-save-temps"))
              or posixpath.normpath(posixpath.join(cwd,word))==source):
            continue
        elif word.startswith("@"):
            raise ValueError("Unexpanded compiler response file")
        else:
            clean.append(word)
    return clean

def codegen(flags):
    result=[]
    skip=False
    isplit=("-I","-D","-U","-isystem","-iquote","-idirafter","-include","-imacros",
            "-resource-dir","-isysroot","--sysroot","-x")
    for word in flags:
        if skip:
            skip=False
        elif word in isplit:
            skip=True
        elif word.startswith(("-I","-D","-U","-isystem","-iquote","-idirafter","-include","-imacros",
                             "-resource-dir=","--sysroot=","-Wp,","-fmodule-map-file=","-fprofile-")):
            continue
        else:
            result.append(word)
    return result+["-fintegrated-cc1"]

def launch(env,tree,mount,here,dst,opts=()):
    return ["bwrap","--unshare-net","--die-with-parent","--ro-bind",env,"/","--bind",tree,mount,
            "--bind",dst,"/experiment","--tmpfs","/tmp","--proc","/proc","--dev","/dev",
            "--chdir",here,"--setenv","HOME","/tmp","--setenv","LC_ALL","C","--setenv","PATH","/usr/bin:/bin",*opts,"--"]

def repo_path(tree,mount,absolute):
    relative=posixpath.relpath(absolute,mount)
    if relative==".." or relative.startswith("../"):
        raise ValueError("Source or build path left package root")
    path=tree/relative
    if not path.resolve().is_relative_to(tree.resolve()):
        raise ValueError("Source or build symlink left package root")
    return path

def configure(env,tree,mount,run_dir,cmds):
    if not cmds:
        return
    for idx,(cwd,argv,opts) in enumerate(cmds[:2]):
        here=repo_path(tree,mount,cwd)
        here.mkdir(parents=True,exist_ok=True)
        out=run_dir/f"configure-{idx}.log"
        if argv[0].endswith("gen-buildsys.sh"):
            repo_path(tree,mount,argv[2]).mkdir(parents=True,exist_ok=True)
        # CMake configuration only. No configure arguments may request a build.
        if any(arg.startswith(("--build","--install")) for arg in argv[1:]):
            continue
        proc=launch(env,tree,mount,cwd,run_dir,
                    [arg for key,val in opts.items() for arg in ("--setenv",key,val)])
        flags=["-DCMAKE_EXPORT_COMPILE_COMMANDS=ON","-DFETCHCONTENT_FULLY_DISCONNECTED=ON"]
        try:
            captured([*proc,*argv,*flags],out)
        except sp.CalledProcessError:
            print(f"CMake configuration incomplete: {out}",flush=True)

def generated_headers(env,tree,mount,run_dir,cwd,original,stderr):
    ninja=repo_path(tree,mount,cwd)/"build.ninja"
    if not ninja.is_file():
        return False
    match=re.search(r"fatal error: '([^']+)' file not found",stderr)
    if not match:
        return False
    missing=match[1]
    proc=launch(env,tree,mount,cwd,run_dir)
    known=captured([*proc,"ninja","-t","targets","all"],run_dir/"ninja-targets.log")
    targets=sorted({row.rsplit(": ",1)[0] for row in known.splitlines() if ": " in row
                    and row.rsplit(": ",1)[0].endswith("/"+missing)})
    if len(targets)!=1 or not re.fullmatch(r"[\w.+/@-]+",targets[0]):
        return False
    target=targets[0]
    guard=captured([*proc,"ninja","-n","-j4",target],run_dir/"last-generator-plan.log")
    # Generator edge dependencies may compile a named generator, but
    # reject package library/program links and generic package object work.
    generator=re.compile(r"(?:protoc|flatc|codegen|generator|gencc|cdac-build-tool|tblgen)",re.I)
    for line in guard.splitlines():
        if re.search(r"\b(CXX|CC|LINK|SOLINK|Building .+ object|Linking .+)",line) and not generator.search(line):
            return False
    captured([*proc,"ninja","-j4",target],run_dir/"last-generator.log")
    return True

def compile_db(tree,mount):
    for path in sorted(tree.rglob("compile_commands.json")):
        for row in load(path):
            argv=row.get("arguments") or shlex.split(row["command"])
            if not argv or not re.fullmatch(r"(?:[\w.+-]+-)?clang(?:\+\+)?(?:-\d+)?",PurePosixPath(argv[0]).name):
                continue
            cwd=row["directory"]
            source=posixpath.normpath(posixpath.join(cwd,row["file"]))
            if source.startswith(mount+"/"):
                yield {"cwd":cwd,"source":source,"argv":argv}

def preprocess(package,run_dir,tree,env,mount,row,number):
    source=repo_path(tree,mount,row["source"])
    if not source.is_file():
        return None
    language="c" if source.suffix==".c" else "c++"
    label=f"{package}-{number:02d}"
    final=inputs/(label+(".i" if language=="c" else ".ii"))
    attempt=run_dir/f"{label}.stderr"
    try:
        flags=normalized(row["argv"],row["source"],row["cwd"])
    except ValueError:
        return None
    if any(flag.startswith(("-fmodule","-fpass-plugin","-fplugin","-fprofile-")) for flag in flags):
        return None
    if not repo_path(tree,mount,row["cwd"]).is_dir():
        return None
    proc=launch(env,tree,mount,row["cwd"],inputs)
    exe="/usr/bin/clang" if language=="c" else "/usr/bin/clang++"
    deps=inputs/(label+".d")
    cmd=[*proc,exe,*flags,"-MD","-MF","/experiment/"+deps.name,"-E",row["source"],"-o","/experiment/"+final.name]
    for retry in range(4):
        try:
            captured(cmd,attempt)
            break
        except sp.CalledProcessError:
            try:
                if not generated_headers(env,tree,mount,run_dir,row["cwd"],flags,attempt.read_text(errors="replace")):
                    final.unlink(missing_ok=True)
                    return None
            except sp.CalledProcessError:
                final.unlink(missing_ok=True)
                return None
    else:
        final.unlink(missing_ok=True)
        return None
    if not final.is_file() or final.stat().st_size==0:
        return None
    generated=[]
    if deps.is_file():
        declarations=shlex.split(deps.read_text().replace(chr(92)+chr(10)," "))[1:]
        generated=sorted({dep for dep in declarations if dep.startswith(mount+"/") and
                          any(part in ("obj","gen","build","artifacts") for part in PurePosixPath(dep).parts)})
    return {"id":label,"name":label,"package":package,"path":str(final),"sha256":sha(final),
            "source":str(source.relative_to(tree)),"source_sha256":sha(source),"language":language,
            "flags":codegen(flags),"pre_argv":list(map(str,cmd)),"observed_argv":row["argv"],"generated_dependencies":generated,
            "bytes":final.stat().st_size}

def select(package, number):
    label=package["package"]
    candidate=next((row for row in sorted(package["records"],key=lambda x:-x["seconds"])
                    if row["project"] and row["revision"] and "clang" in row["compiler"]),None)
    if candidate is None:
        raise ValueError(f"No pinned Clang build for {label}")
    path=worker_log(candidate["qb"],label)
    if path is None:
        raise ValueError(f"Worker log unavailable for {label}")
    text=path.read_text(errors="replace")
    mount=location(text,label)
    run_dir=sandbox/label
    run_dir.mkdir(parents=True,exist_ok=True)
    tree=source_checkout(run_dir,candidate["project"],candidate["revision"])
    env=exact_root(run_dir,text,candidate["qb"])
    actual,cfg=commands(text,mount)
    configure(env,tree,mount,run_dir,cfg)
    # Prefer the original compiler invocation, then the matching CMake graph.
    unique={}
    for row in (*actual,*compile_db(tree,mount)):
        source=repo_path(tree,mount,row["source"])
        if source.is_file() and not re.search(r"/(?:tests?|googletest|gtest|samples?)/",row["source"]):
            unique.setdefault(row["source"],row)
    ranked=sorted(unique,key=lambda key:(repo_path(tree,mount,key).stat().st_size,key),reverse=True)
    if len(ranked)<number+10:
        raise ValueError(f"{label} compiler graph has only {len(ranked)} eligible source paths")
    # Select across ranks instead of putting all large sources into training.
    spread=[ranked[round(i*(len(ranked)-1)/39)] for i in range(40)]
    ordered=list(dict.fromkeys(spread+ranked))
    completed=[]
    for source in ordered[:120]:
        check_bound()
        result=preprocess(label,run_dir,tree,env,mount,unique[source],len(completed))
        if result and all(result["source_sha256"]!=r["source_sha256"] for r in completed):
            completed.append({**result,"project":candidate["project"],"revision":candidate["revision"],"qb":candidate["qb"]})
            if len(completed)==number+10:
                break
    if len(completed)<number+10:
        raise ValueError(f"{label} prepared {len(completed)} TUs, requires {number+10}")
    training_slots={round(i*(len(completed)-1)/(number-1)) for i in range(number)}
    train=[row for i,row in enumerate(completed) if i in training_slots]
    held=[row for i,row in enumerate(completed) if i not in training_slots]
    save(evidence/f"{label}-corpus.json",{"train":train,"heldout":held,"root_receipt":load(run_dir/"root-receipt.json"),
        "worker_log_sha256":sha(path),"source_revision":candidate["revision"],"compile_graph_paths":len(unique)})
    return train,held

def main():
    sandbox.mkdir(exist_ok=True)
    inputs.mkdir(exist_ok=True)
    data=load(evidence/"workload.json")
    top=[row for row in data["rank"] if row["package"]!="chromium-efl" and "clang" in row["compiler"]][:4]
    if len(top)<2:
        raise ValueError("Workload evidence cannot establish two non-Chromium Clang training sources")
    total=sum(row["seconds"] for row in top)
    weights=[min(8,max(3,math.floor(30*row["seconds"]/total+.5))) for row in top]
    while sum(weights)>30:
        spot=next(i for i in reversed(range(len(weights))) if weights[i]>3)
        weights[spot]-=1
    save(evidence/"package-selection.json",{"method":"Top four recorded non-Chromium Clang workloads. Each package receives 3–8 TUs by workload proxy share, total at most 30.",
         "rows":[{"package":row["package"],"share":row["share"],"train":weight,"heldout":10}
                  for row,weight in zip(top,weights)]})
    train=[]
    held={}
    for row,weight in zip(top,weights):
        try:
            record=evidence/(row["package"]+"-corpus.json")
            if record.exists():
                saved=load(record);ready,holdout=saved["train"],saved["heldout"]
            else:
                ready,holdout=select(row,weight)
        except (OSError,ValueError,sp.SubprocessError) as error:
            diagnostics=sandbox/row["package"]
            small={p.name:p.read_text(errors="replace")[-4000:] for p in
                   sorted(diagnostics.glob("*.log"))[-10:] if p.is_file()}
            save(evidence/(row["package"]+"-failure.json"),{"package":row["package"],"reason":str(error),"diagnostics":small})
            print(error,flush=True); continue
        train.extend(ready)
        held[row["package"]]=holdout
    hashes={row["source_sha256"] for row in train}
    if any(row["source_sha256"] in hashes for rows in held.values() for row in rows):
        raise ValueError("Source identity is shared across E6 training and holdouts")
    original_holdouts=root/"archive/task237/local/chromium-inputs.json"
    if {row["sha256"] for row in train}&{row["sha256"] for row in load(original_holdouts)}:
        raise ValueError("A new training TU reused an existing Chromium holdout digest")
    save(evidence/"additional-training.json",train)
    save(evidence/"heldout-inputs.json",held)

if __name__=="__main__":
    main()
