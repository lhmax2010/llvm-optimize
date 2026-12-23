"""Estimate compile load from the two archived Unified worker and controller logs."""
from collections import Counter
from functools import lru_cache
import hashlib
import re
from statistics import median
from urllib.parse import quote
from urllib.request import urlopen
from urllib.error import URLError
import xml.etree.ElementTree as ET

from shared import load, phases, qb, save, work

qbs=(1258155,1258156)
evidence=phases[244]
cache=work/"worker-logs"
prefix=re.compile(r"^\[\s*(\d+)s\]\s*(.*)")
cpp=re.compile(r"\.(?:cc|cpp|cxx|c\+\+|C)\b")
c=re.compile(r"\.c\b")
clang=re.compile(r"(?<![\w-])(?:[\w.-]+-)?clang(?:\+\+)?(?:-\d+)?(?![\w.-])")
gcc=re.compile(r"(?<![\w-])(?:[\w.-]+-)?(?:g\+\+|gcc)(?:-\d+)?(?![\w.-])")


def overview(number):
    doc=load(qb/f"{number}-overview.json")
    return {row[0].strip():row[1].strip() for row in doc["tables"] if len(row)==2}


def worker_log(number, package):
    home=qb/"builds"/str(number)/"x86_64"/"worker"/(package+".txt")
    if home.is_file():
        return home
    url=overview(number)["Download_URL"].replace("http://","https://",1).rstrip("/")
    path=cache/str(number)/(package+".txt")
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        target=url+"/builddata/buildlogs/standard/x86_64/succeeded/"+quote(package,safe="")+".buildlog.txt"
        try:
            with urlopen(target,timeout=15) as stream:
                content=stream.read(64*1024**2+1)
            if len(content)>64*1024**2 or not re.search(br"\[\s*\d+s\]",content[:10_000]):
                return None
            path.write_bytes(content)
        except (URLError,TimeoutError,OSError,ValueError):
            return None
    return path


def analyze(text):
    jobs=[]
    counts=Counter()
    compilers=Counter()
    choices=set()
    timed=[]
    active=False
    cumulative=None
    first=None
    last=None
    for line in text.splitlines():
        match=prefix.match(line)
        if not match:
            continue
        timestamp,body=int(match[1]),match[2]
        if "Executing(%build)" in body:
            first=timestamp if first is None else first
            active=True
        elif active and re.search(r"Executing\(%(?:install|check|clean)\)",body):
            last=timestamp
            active=False
        if exact:=re.search(r"TYPE COMPILE_O steps=(\d+) total_ms=(\d+)",body):
            cumulative={"steps":int(exact[1]),"seconds":int(exact[2])/1000}
        if not active:
            continue
        if body.startswith("+") and re.search(r"\b(?:make|ninja|cmake\s+--build)\b",body):
            jobs.extend(int(n) for n in re.findall(r"(?:-j\s*|--parallel[ =]+)([1-9]\d*)",body))
        if "compiler identification is Clang" in body:
            choices.add("clang")
        if "compiler identification is GNU" in body:
            choices.add("gcc")
        if re.fullmatch(r"\* is_clang=true",body.strip()):
            choices.add("clang")
        if re.search(r"(?:export\s+)?(?:CXX|CC)=",body):
            if clang.search(body):
                choices.add("clang")
            if gcc.search(body):
                choices.add("gcc")
        actual=bool(re.search(r"\s-c\s",body) and (clang.search(body) or gcc.search(body) or
                                   re.search(r"(?:^|\s|/)(?:cc|c\+\+)\s",body)))
        object_step=bool(re.search(r"\b(?:Building (?:C|CXX) object|CC\s+(?:\([^)]*\)\s+)?\S+\.o|CXX\s+(?:\([^)]*\)\s+)?\S+\.o)",body))
        if "CMakeScratch/TryCompile" in body or not (actual or object_step):
            continue
        if cpp.search(body) or "CXX object" in body or re.search(r"\bCXX\s",body):
            counts["C++"]+=1
        elif c.search(body) or "C object" in body or re.search(r"\bCC\s",body):
            counts["C"]+=1
        else:
            continue
        if actual:
            compilers["clang" if clang.search(body) else "gcc" if gcc.search(body) else "generic"]+=1
        timed.append(timestamp)
    selected={k for k,v in compilers.items() if v and k!="generic"} or choices
    compiler="+".join(sorted(selected)) if selected else "unknown"
    if timed:
        # Only count the union of shorts gaps between compilations. This
        # excludes setup, packaging, tests and long link/packaging tails.
        gaps=[b-a for a,b in zip(timed,timed[1:]) if b>a]
        gap_cap=max(3,min(30,3*median(gaps))) if gaps else 1
        occupied=1+sum(min(b-a,gap_cap) for a,b in zip(timed,timed[1:]) if b>=a)
    else:
        occupied=None
    return {"language":"/".join(k for k in ("C","C++") if counts[k]) or "unknown",
            "compiler":compiler,"observed_compile_steps":dict(counts),
            "driver_commands":dict(compilers),"jobs":int(median(jobs)) if jobs else None,
            "compile_active_wall_s":occupied,"build_wall_s":max(0,last-first) if first is not None and last is not None else None,
            "compile_edge_elapsed":cumulative}


@lru_cache(maxsize=4)
def revisions(number):
    manifest=qb/"builds"/str(number)/"manifest.xml"
    return {row.get("name"):row.get("revision") for row in ET.parse(manifest).iter("project")}


def source_id(number,package,fallback):
    if fallback:
        return fallback["project"],fallback["revision"]
    alias={"coreclr":"platform/upstream/dotnet/runtime"}
    projects=revisions(number)
    candidates=[name for name in projects if name==alias.get(package) or name.rsplit("/",1)[-1]==package]
    return (candidates[0],projects[candidates[0]]) if len(candidates)==1 else (None,None)


def audit():
    scans={}
    with (qb/"scanned.jsonl").open() as rows:
        import json
        for line in rows:
            row=json.loads(line)
            if row["new"] in qbs and row["arch"]=="x86_64":
                scans[row["new"],row["package"]]=row
    all_rows=[]
    for number in qbs:
        index=load(qb/"builds"/str(number)/"x86_64"/"buildtime.json")
        head=sorted(index,key=lambda name:index[name].get("duration") or 0,reverse=True)[:55]
        for package, description in index.items():
            fallback=scans.get((number,package))
            raw_path=qb/"builds"/str(number)/"x86_64"/"worker"/(package+".txt")
            if package in head and not raw_path.is_file():
                raw_path=worker_log(number,package)
            raw=None
            if raw_path and raw_path.is_file():
                raw=raw_path.read_bytes()
                detail=analyze(raw.decode(errors="replace"))
            else:
                legacy=fallback["logs"][0] if fallback and fallback.get("logs") else None
                detail={"compiler":legacy["label"] if legacy else "unknown","language":"unknown",
                        "observed_compile_steps":{},"jobs":None,"compile_active_wall_s":None,
                        "compile_edge_elapsed":None}
            project,revision=source_id(number,package,fallback)
            all_rows.append({"qb":number,"package":package,"wall":description.get("duration") or 0,
                            "status":description["status"],"project":project,"revision":revision,
                            "log_sha256":hashlib.sha256(raw).hexdigest() if raw is not None else None,
                            "log_path":str(raw_path) if raw is not None else None,**detail})
        print(number,len(index),"worker timings catalogued",flush=True)
    calibrated=[row["compile_active_wall_s"]*row["jobs"]/row["wall"]
                for row in all_rows if row["wall"] and row["jobs"] and row["compile_active_wall_s"]]
    typical=median(calibrated) if calibrated else 1.0
    by_package={}
    for row in all_rows:
        if row["compile_edge_elapsed"]:
            row["seconds"]=row["compile_edge_elapsed"]["seconds"]
            row["method"]="sum of recorded compile-edge elapsed intervals"
        elif row["compile_active_wall_s"] and row["jobs"]:
            row["seconds"]=min(row["compile_active_wall_s"],row["wall"])*row["jobs"]
            row["method"]="capped compile announcement windows times configured parallelism"
        else:
            row["seconds"]=row["wall"]*typical
            row["method"]="package wall with median measured workers/window conversion"
        by_package.setdefault(row["package"],[]).append(row)
    total=sum(row["seconds"] for row in all_rows)
    result=[]
    for package,rows in by_package.items():
        score=sum(row["seconds"] for row in rows)
        labels=sorted({row["compiler"] for row in rows}-{ "unknown" })
        language=sorted({row["language"] for row in rows}-{ "unknown" })
        result.append({"package":package,"seconds":score,"share":score/total,
                       "language":"/".join(language) or "unknown","compiler":"/".join(labels) or "unknown",
                       "records":rows})
    result.sort(key=lambda r:(-r["seconds"],r["package"]))
    coverage=[]
    for row in result:
        coverage.append({"package":row["package"],"share":row["share"]})
        if sum(group["share"] for group in coverage)>=.80:
            break
    save(evidence/"workload.json",{"qbs":qbs,"arch":"x86_64","top15":result[:15],"rank":result,
         "covered_80_percent":coverage,"combined_cpu_proxy_seconds":total,"wall_conversion":typical,
         "coverage_warning":"Log timestamps and actual compiler CPU are different. Summed edge elapsed includes scheduling effects; inferred package CPU is approximate."})

if __name__=="__main__":
    audit()
