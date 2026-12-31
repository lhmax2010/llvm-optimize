import m_log as g2_log
import csv
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

from acquire import DATA, OUT, git
from d_probe import OVERLAYS, compiler, probe, run
import testsuite

label, rev, base = sys.argv[1:4]
workers=int(sys.argv[4]) if len(sys.argv)>4 else 3
OUTF=OUT/f"m-testsuite-{label}.tsv"
tree_tag=os.environ.get("E_TEST_TREE_TAG","")
TREE=DATA/"m"/f"suite-{label}{tree_tag}"
OVERLAYS[label]=Path(os.environ.get("E_HEADER_ROOT",DATA/"m/headers"))/label

def setup():
    if not (TREE/".ready").exists():
        TREE.mkdir(exist_ok=True)
        with subprocess.Popen(["git","-C",DATA/"gcc","archive",rev,"libstdc++-v3/testsuite"],
                             stdout=subprocess.PIPE) as src:
            subprocess.run(["tar","-x","--strip-components=2","-C",TREE],stdin=src.stdout,check=True)
            src.stdout.close()
            assert src.wait()==0
        (TREE/".ready").touch()
    for sub in ("work","tmp"): (TREE/sub).mkdir(exist_ok=True)
    for group in ("R",label):
        for source in ("testsuite_hooks.cc","testsuite_allocator.cc"):
            out= TREE/"work"/f"{group}-{source}.o"
            if out.is_file():
                continue
            probe.admit()
            obj=compiler(group,["-std=gnu++23","-I/test/util","-c","util/"+source,
                           "-o","work/"+out.name],TREE,bounded=True)
            assert obj["rc"]==0,obj

def pick():
    with (OUT/"d-testsuite.tsv").open() as file:
        baseline={row["path"] for row in csv.DictReader(file,delimiter="\t")}
    extra={p.removeprefix("libstdc++-v3/testsuite/") for p in git("diff","--name-only",base+".."+rev,"--",
                     "libstdc++-v3/testsuite").splitlines()}
    if label.startswith("L2"):
        for sub in ("flat_map","flat_multimap","flat_set","flat_multiset","mdspan"):
            extra |= {p.relative_to(TREE).as_posix() for p in (TREE/"23_containers"/sub).rglob("*") if p.is_file()}
    for name in sorted(baseline):
        path=TREE/name
        if not path.is_file():
            old=testsuite.TREE/name
            if old.is_file():
                path.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(old,path)
    # Extended test paths are the changed test directories plus the feature suites.
    if label.startswith("L2"):
        for name in tuple(extra):
            p=TREE/name
            if p.suffix in (".cc",".cpp",".C") and p.exists():
                extra |= {x.relative_to(TREE).as_posix() for x in p.parent.glob("*") if x.is_file()}
    entries=[]
    for name in sorted(extra|baseline):
        path=TREE/name
        if not path.is_file():
            if name in baseline: entries.append((name,None))
            continue
        raw=path.read_text(errors="replace")
        if name in baseline or path.suffix in (".cc",".cpp",".C") and testsuite.DG_RUN.search(raw) and not testsuite.DG_ERROR.search(raw):
            entries.append((name,raw))
    return entries

def evaluate(item):
    index,(name,text)=item
    if text is None:
        return name,"MISSING","no test source","",""
    if "dg-require-effective-target ia32" in text:
        return name,"MISSING","ia32 target","",""
    if "dg-require-cpp-feature-test __cpp_lib_stacktrace" in text:
        return name,"MISSING","stacktrace target","",""
    options=testsuite.options(text)
    if name.endswith("/asan-append.cc"):options.append("-fsanitize=address")
    if "-fsanitize=address" in options:options.append("-no-pie")
    if "-std=gnu++23" in options and re.search(r"dg-do run[^\n]*target c\+\+26",text):
        options[options.index("-std=gnu++23")]="-std=gnu++2c"
    if "dg-require-debug-mode" in text:
        options.append("-D_GLIBCXX_DEBUG")
    if "dg-require-effective-target c++17" in text and not any(re.search(r"\+\+(?:17|20|23|2c)$",x) for x in options if x.startswith("-std")):
        return name,"MISSING","C++17 requirement","",""
    negative=bool(re.search(r"dg-shouldfail|dg-do[^\n]*\bxfail\s+\*-\*-\*",text))
    extra=[]
    for more in re.findall(r'\bdg-additional-sources\s+"([^"]*)"',text):
        extra.extend(str(Path(name).parent/n) for n in shlex.split(more))
    libs=[x for x in options if x.startswith("-l")]
    args=["-I/test/util","-I/test/util/ext","-I/test",*[x for x in options if x not in libs],name,*extra]
    binary=f"work/test-{index}"
    def attempt(group, helper=False):
        helpers=[f"work/{group}-{s}.o" for s in ("testsuite_hooks.cc","testsuite_allocator.cc")] if helper else []
        obj=compiler(group,[*args,*helpers,*libs,"-o",binary],TREE,timeout=60,bounded=True)
        if obj["rc"]:
            return ("compile",obj["rc"],testsuite.take_first(obj["stderr"]))
        out=run(["/test/"+binary],TREE,timeout=16,bounded=True)
        return ("run",out["rc"],testsuite.take_first(out["stderr"]))
    def passed(v):
        return v[0]=="run" and (v[1]==0 if not negative else v[1] in (-6,134) and bool(v[2]))
    try:
        tip=attempt(label)
        helped=False
        if tip[0]=="compile" and "undefined reference" in tip[2] and "-D_GLIBCXX_DEBUG" not in options:
            helped=True
            tip=attempt(label,True)
        if passed(tip):
            return name,"PASS","expected rejection" if negative else "passed",repr(tip),""
        ref=attempt("R",helped)
        pointer=all("cannot convert" in v[2] for v in (ref,tip)) and name.endswith("allocator/ext_ptr.cc")
        if ref==tip or pointer:
            return name,"R-FAIL","same reference failure",repr(tip),repr(ref)
        return name,"FAIL","reference passes" if passed(ref) else "different from reference",repr(tip),repr(ref)
    finally:
        (TREE/binary).unlink(missing_ok=True)

def main():
    setup()
    jobs=pick()
    if OUTF.is_file():
        done={row["path"] for row in csv.DictReader(OUTF.open(),delimiter="\t")}
    else:
        done=set()
    pending=[(i,entry) for i,entry in enumerate(jobs) if entry[0] not in done]
    print(label,"scheduled",len(jobs),"pending",len(pending),flush=True)
    with OUTF.open("a",newline="") as f, ThreadPoolExecutor(max_workers=workers) as pool:
        writer=csv.writer(f,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
        if not done:
            writer.writerow(("path","status","classification","candidate","R"))
        for i in range(0,len(pending),workers):
            probe.admit()
            writer.writerows(r[:3]+("","") for r in pool.map(evaluate,pending[i:i+workers]))
            f.flush()
            if i % (40*workers)==0: print(label,i+min(workers,len(pending)-i),"/",len(pending),flush=True)
    with OUTF.open() as f:
        rows=list(csv.DictReader(f,delimiter="\t"))
    print(label,dict(Counter(x["status"] for x in rows)),flush=True)

if __name__=="__main__": main()
