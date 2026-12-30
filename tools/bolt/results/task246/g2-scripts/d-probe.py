"""Run the reference compiler and runtime on an explicit header overlay."""
import csv
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shlex
import shutil
import sys

from acquire import DATA, OUT
import probe
import testsuite

WORK = DATA / "d"
RUN = WORK / "probe"
TREE = WORK / "testsuite"
BASE_HEADERS = DATA / "R" / "root" / probe.PREFIX
OVERLAYS = {"R": BASE_HEADERS, "S0": WORK / "headers", "S2": DATA / "S2/root" / probe.PREFIX}

def compiler(group, args, test=RUN, **kwargs):
    mounts = ("--ro-bind", str(OVERLAYS[group]), "/" + probe.PREFIX)
    return probe.compiler("R", args, test, extra=mounts, **kwargs)

def run(args, test=RUN, **kwargs):
    return probe.command("R", args, test, **kwargs)

def suite():
    if not TREE.is_dir():
        shutil.copytree(testsuite.TREE, TREE, ignore=shutil.ignore_patterns("work", "tmp"))
    (TREE/"work").mkdir(exist_ok=True)
    with (OUT/"testsuite.tsv").open() as stream:
        original=list(csv.DictReader(stream,delimiter="\t"))
    assert len(original)==813 and len({row["path"] for row in original})==813
    kits = ("testsuite_hooks.cc", "testsuite_allocator.cc")
    for group in ("R","S0"):
        for name in kits:
            probe.admit()
            receipt=compiler(group,["-std=gnu++23","-I/test/util","-c","util/"+name,
                                    "-o",f"work/{group}-{name}.o"],TREE,bounded=True)
            assert receipt["rc"]==0, receipt

    def step(group,args,bin):
        compiled=compiler(group,args,TREE,timeout=55,bounded=True)
        if compiled["rc"]:
            return ("compile",compiled["rc"],testsuite.take_first(compiled["stderr"]))
        outcome=run([f"/test/{bin}"],TREE,timeout=12,bounded=True)
        return ("run",outcome["rc"],testsuite.take_first(outcome["stderr"]))

    def evaluate(item):
        idx, row = item
        rel = row["path"]
        text = (TREE/rel).read_text(errors="replace")
        args = testsuite.options(text)
        if "dg-require-debug-mode" in text:
            args.append("-D_GLIBCXX_DEBUG")
        result = [rel," ".join(args)]
        if row["classification"]=="target-selector":
            return (*result,"MISSING","target-selector","","","")
        if "dg-require-effective-target ia32" in text:
            return (*result,"MISSING","ia32 effective target","","","")
        if "dg-require-cpp-feature-test __cpp_lib_stacktrace" in text:
            return (*result,"MISSING","stacktrace effective target","","","")
        negative = bool(re.search(r"dg-shouldfail|dg-do[^\n]*\bxfail\s+\*-\*-\*",text))
        extra = []
        for more in re.findall(r'\bdg-additional-sources\s+"([^"]*)"',text):
            extra.extend(str(Path(rel).parent/name) for name in shlex.split(more))
        library_args = [arg for arg in args if arg.startswith("-l")]
        flags = [arg for arg in args if arg not in library_args]
        bin = f"work/test-{idx}"
        prefix = ["-I/test/util","-I/test/util/ext","-I/test",*flags,rel,*extra]
        def test(group, helpers=False):
            harness = [f"work/{group}-{name}.o" for name in kits] if helpers else []
            return step(group,[*prefix,*harness,*library_args,"-o",bin],bin)
        def passed(outcome):
            phase, rc, stderr = outcome
            return phase=="run" and (not rc if not negative else rc in (-6,134) and bool(stderr))
        try:
            s0=test("S0")
            helpers=False
            if not passed(s0) and s0[0]=="compile" and "undefined reference" in s0[2] and "-D_GLIBCXX_DEBUG" not in flags:
                helpers=True
                s0=test("S0",helpers=True)
            if passed(s0):
                return (*result,"PASS","expected runtime rejection" if negative else "passed",repr(s0),"","")
            ref=test("R",helpers=helpers)
            if passed(ref):
                category="S0-only regression"
            elif ("from_range" in rel or "range" in Path(rel).stem) and re.search(r"no member|not a member|no matching",ref[2]):
                category="S0 failed, R lacks the requested range API"
            elif ref==s0 or ref[1]==s0[1] and ref[0]==s0[0] and ref[2].strip()==s0[2].strip():
                category="same failure on R"
            else:
                category="both fail with different diagnostics"
            return (*result,"FAIL",category,repr(s0),repr(ref),str(helpers))
        finally:
            (TREE/bin).unlink(missing_ok=True)

    path = OUT/"d-testsuite.tsv"
    with path.open("w",newline="") as stream, ThreadPoolExecutor(max_workers=2) as pool:
        writer=csv.writer(stream,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
        writer.writerow(("path","flags","status","classification","S0","R","used_helpers"))
        for i in range(0,len(original),2):
            probe.admit()
            writer.writerows(pool.map(evaluate,enumerate(original[i:i+2],i)))
            stream.flush()
            if i % 80 == 0:
                print(f"testsuite {i+2}/{len(original)}",flush=True)
    with path.open() as stream:
        rows=list(csv.DictReader(stream,delimiter="\t"))
    print(Counter(row["status"] for row in rows),flush=True)

def smoke():
    RUN.mkdir(exist_ok=True)
    for name in ("layout.cpp","mixed-caller.cpp","mixed-callee.cpp","mixed.hpp","containers.cpp"):
        shutil.copy2(probe.PROBES/name,RUN/name)
    shutil.copy2(OUT/"d-from-range.cpp",RUN/"from-range.cpp")
    results = []
    for group in ("R","S0"):
        for mode in ("gnu++17","gnu++23"):
            probe.admit()
            target=f"layout-{group}-{mode}"
            flags=[f"-std={mode}","-g","-fno-eliminate-unused-debug-types","layout.cpp","-o",target]
            built=compiler(group,flags)
            result=run([f"/test/{target}"]) if built["rc"]==0 else None
            dwarf=probe.dwarf_layout(RUN/target) if result and result["rc"]==0 else {}
            results.append({"name":"layout","group":group,"mode":mode,"args":flags,
                            "compile":built,"run":result,"dwarf":dwarf})
        for mode in ("gnu++17","gnu++20","gnu++23","gnu++2c"):
            for debug in (False,True):
                probe.admit()
                flags=[f"-std={mode}",*(["-D_GLIBCXX_DEBUG"] if debug else []),"from-range.cpp","-o","range"]
                if group=="S0" and mode in ("gnu++23","gnu++2c"):
                    flags.insert(0,"-DEXPECT_RANGE")
                built=compiler(group,flags)
                result=run(["/test/range"]) if built["rc"]==0 else None
                results.append({"name":"from_range","group":group,"mode":mode,"debug":debug,"args":flags,
                                "compile":built,"run":result})
                if group=="S0" and mode in ("gnu++23","gnu++2c") and built["rc"]:
                    filtered=["-DSKIP_DEQUE_INSERT",*flags]
                    rebuilt=compiler(group,filtered)
                    outcome=run(["/test/range"]) if rebuilt["rc"]==0 else None
                    results.append({"name":"from_range_except_deque_insert","group":group,"mode":mode,
                                    "debug":debug,"args":filtered,"compile":rebuilt,"run":outcome})
    flags=["-std=gnu++23","-O1","-g","-fsanitize=address","-fno-omit-frame-pointer","-fsized-deallocation","-no-pie"]
    for a,b in (("R","S0"),("S0","R")):
        probe.admit()
        caller=compiler(a,[*flags,"-c","mixed-caller.cpp","-o","caller.o"])
        callee=compiler(b,[*flags,"-c","mixed-callee.cpp","-o","callee.o"])
        linked=compiler("R",[*flags,"caller.o","callee.o","-o","mixed"]) if caller["rc"]==callee["rc"]==0 else None
        result=run(["/test/mixed"],extra=("--setenv","ASAN_OPTIONS","detect_leaks=0")) if linked and linked["rc"]==0 else None
        results.append({"name":"mixed","groups":[a,b],"flags":flags,"caller":caller,"callee":callee,"link":linked,"run":result})
    (OUT/"d-probes.json").write_text(json.dumps(results,indent=2)+"\n")
    for row in results:
        if row["name"]=="layout":
            print(row["group"],row["mode"],len(row["dwarf"]),row["run"] and row["run"]["rc"])
        else:
            print(row["name"],row.get("group",row.get("groups")),row.get("mode"),row.get("debug"),
                  row["run"] and row["run"]["rc"],(row.get("compile") or {}).get("stderr","")[:250])

if __name__ == "__main__":
    {"suite": suite, "smoke": smoke}[sys.argv[1]]()
