"""Run selected GCC dg-do run tests without a GCC rebuild or DejaGnu."""
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import re
import shlex
import subprocess as sp
from probe import admit, compiler, command
from acquire import DATA, OUT

TREE=DATA/"testsuite-s2"
CONTAINERS={"vector","string","deque","list","forward_list","map","set","multimap","multiset",
            "unordered_map","unordered_set","unordered_multimap","unordered_multiset",
            "flat_map","flat_multimap","flat_set","flat_multiset"}
DG_RUN=re.compile(r"\bdg-do\s+run\b")
DG_ERROR=re.compile(r"\bdg-(?:error|excess-errors)\b")

def extract():
    if (TREE/".ready").is_file():
        return
    TREE.mkdir(exist_ok=True)
    with sp.Popen(["git","-C",DATA/"gcc","archive","S2","libstdc++-v3/testsuite"],stdout=sp.PIPE) as git:
        sp.run(["tar","-x","--strip-components=2","-C",TREE],stdin=git.stdout,check=True)
        git.stdout.close()
        if git.wait():
            raise RuntimeError("Test source archive failed")
    (TREE/".ready").touch()

def selected():
    for parent in (TREE/"23_containers",TREE/"20_util"):
        for directory in sorted(parent.iterdir()):
            chosen=directory.name in CONTAINERS if parent.name=="23_containers" else directory.name.startswith("allocator")
            if not chosen or not directory.is_dir():
                continue
            for path in sorted(directory.rglob("*")):
                if path.suffix not in (".cc",".C",".cpp"):
                    continue
                text=path.read_text(errors="replace")
                if DG_RUN.search(text) and not DG_ERROR.search(text):
                    yield path,text

def options(text):
    mode=["-std=gnu++23"]
    result=[]
    for match in re.finditer(r'\bdg-options\s+"([^"]*)"',text):
        for option in shlex.split(match[1]):
            if option.startswith("-std="):
                mode=[option]
            else:
                result.append(option)
    return [*mode,*result]

def take_first(text):
    first=next((line for line in text.splitlines() if re.search(r"error:|undefined reference|Assertion|fatal|terminate",line,re.I)),None)
    return (first or text.strip())[:700]

def try_one(group,argv,binary):
    compile=compiler(group,argv,TREE,timeout=55,bounded=True)
    if compile["rc"]:
        return compile["rc"],take_first(compile["stderr"]),"compile"
    result=command(group,[f"/test/{binary}"],TREE,timeout=12,bounded=True)
    return result["rc"],take_first(result["stderr"]),"run"

def test_case(item):
    index,(path,text)=item
    rel=path.relative_to(TREE)
    binary=f"work/t-{index}.elf"
    std=options(text)
    if "dg-require-debug-mode" in text:
        std.append("-D_GLIBCXX_DEBUG")
    negative=bool(re.search(r"dg-shouldfail|dg-do[^\n]*\bxfail\s+\*-\*-\*",text))
    if any(re.search(r'\bdg-do\s+run\s*\{\s*target\s+(?:c\+\+26|c\+\+2c)\b',line)
           for line in text.splitlines()) and not any(o in ("-std=gnu++2c","-std=c++2c") for o in std):
        return rel," ".join(std),"MISSING","target-selector","C++26 target in the source directive", ""
    args=["-I/test/util","-I/test/util/ext","-I/test",*std,str(rel)]
    additional=re.findall(r'\bdg-additional-sources\s+"([^"]*)"',text)
    for names in additional:
        args.extend(str(rel.parent/name) for name in shlex.split(names))
    args.extend(["-o",binary])
    try:
        rc,detail,phase=try_one("S2",args,binary)
        if not rc:
            if negative:
                return rel," ".join(std),"FAIL","run","Expected runtime rejection", "unexpected pass"
            return rel," ".join(std),"PASS","run","",""
        if negative and phase=="run" and rc in (-6,134) and detail:
            return rel," ".join(std),"PASS","run",detail,"expected runtime rejection"
        ref_rc,ref_detail,_=try_one("R",args,binary)
        if not ref_rc:
            category="S2-only failure versus R"
        elif any(x in detail for x in ("bits/stl_tree.h","bits/hashtable.h","GLIBCXX_3.4.34","bits/stl_vector.h","bits/basic_string")):
            category="backport-path candidate"
        elif rc==124:
            category="bounded-out"
        elif re.search(r"testsuite|No such file|undefined reference|c\+\+26|unsupported",detail,re.I):
            category="harness or missing dependency"
        else:
            category="needs triage"
        return rel," ".join(std),"FAIL",phase,detail,category+(f"; R: {ref_detail}" if ref_rc else "")
    finally:
        (TREE/binary).unlink(missing_ok=True)

def main():
    extract()
    (TREE/"work").mkdir(exist_ok=True)
    (TREE/"tmp").mkdir(exist_ok=True)
    cases=list(enumerate(selected()))
    path=OUT/"testsuite.tsv"
    done=set()
    if path.is_file():
        with path.open() as stream:
            done={row["path"] for row in csv.DictReader(stream,delimiter="\t")}
    with path.open("a",newline="") as stream, ThreadPoolExecutor(max_workers=2) as pool:
        writer=csv.writer(stream,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
        if not done:
            writer.writerow(("path","argv_std_options","status","phase","diagnostic","classification"))
        pending=[case for case in cases if str(case[1][0].relative_to(TREE)) not in done]
        for index in range(0,len(pending),2):
            admit()
            writer.writerows(pool.map(test_case,pending[index:index+2]))
            stream.flush()
            if index%80==0:
                print(f"testsuite {index+2}/{len(pending)}",flush=True)
    print(f"Selected {len(cases)} tests")

if __name__=="__main__":
    main()
