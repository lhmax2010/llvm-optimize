import m_log as g2_log,os
"""Run newly added DejaGnu regressions against their old and applied counterparts."""
import json
from pathlib import Path
import re
import shutil
import sys
import subprocess as sp

from acquire import DATA, OUT
from d_probe import OVERLAYS, compiler, probe, run

result_file=OUT/"m-added-regressions.json"
if result_file.is_file():
    old=json.loads(result_file.read_text())
    if len(old)==108 and all(r["expected"]==r["pass"] for r in old):
        print("The full regression result for the applied trees is already recorded.",flush=True)
        raise SystemExit(0)
ROOT=DATA/"m/regressions"
ROOT.mkdir(exist_ok=True)
TESTSUITE="libstdc++-v3/testsuite/"
if not (ROOT/"util").is_dir():
    with sp.Popen(["git","-C",DATA/"gcc","archive","refs/verify/g5-l1",TESTSUITE+"util"],stdout=sp.PIPE) as stream:
        sp.run(["tar","-x","--strip-components=2","-C",ROOT],stdin=stream.stdout,check=True)
        stream.stdout.close()
        assert stream.wait()==0

def source(ref, path):
    return sp.check_output(["git","-C",DATA/"gcc","show",ref+":"+path])

for group in ("S1","L1F5","L2F5"):
    OVERLAYS[group]=DATA/("e/release-headers" if group=="S1" else "m/headers")/group
modes=["gnu++98","gnu++11","gnu++17","gnu++20","gnu++23","gnu++2c"]
cases=[
    ("multi","23_containers/unordered_multimap/modifiers/initializer-list-key-groups.cc",modes[1:],"run"),
    ("fill","20_util/specialized_algorithms/uninitialized_fill/120931.cc",modes[:1],"compile"),
    ("deque","23_containers/deque/modifiers/insert/insert_range_overloads.cc",modes[4:],"run"),
    ("ctad","23_containers/map/cons/from_range_cvref.cc",modes[4:],"compile"),
    ("diagnostic","std/ranges/diagnostic-scope.cc",modes[3:],"warning"),
]
rows=[]
for name, file, standards, kind in cases:
    path="test-"+name+".cc"
    (ROOT/path).write_bytes(source("refs/verify/g5-l1",TESTSUITE+file))
    groups=("S0","L1F5","S1","L2F5") if name in ("multi","fill","diagnostic") else ("S0","L1F5","L2F5")
    if name in ("multi","fill"):
        groups=("R",*groups)
    for group in groups:
        for std in standards:
            for debug in (False,True):
                probe.admit()
                switches=["-std="+std,*(["-D_GLIBCXX_DEBUG"] if debug else []),"-I/test/util"]
                if kind not in ("run","compile"):
                    switches.append("-Wpedantic")
                flags=[path,"-o","result.elf"] if kind=="run" else ["-fsyntax-only",path]
                compiled=compiler(group,[*switches,*flags],ROOT)
                ran=run(["/test/result.elf"],ROOT) if kind=="run" and compiled["rc"]==0 else None
                passed=compiled["rc"]==0 and (kind=="compile" or kind=="run" and ran["rc"]==0
                       or kind=="warning" and "zero-size array" in compiled["stderr"])
                expected=group in ("R","L1F5","L2F5")
                rows.append({"case":name,"test":file,"group":group,"mode":std,"debug":debug,
                             "pass":passed,"expected":expected,"compile":compiled,"run":ran})
    print(name, "checked", sum(row["case"]==name for row in rows), flush=True)
(OUT/"m-added-regressions.json").write_text(json.dumps(g2_log.clean(rows),indent=2)+"\n")
for row in rows:
    if row["pass"] != row["expected"]:
        print("UNEXPECTED",row["case"],row["group"],row["mode"],row["debug"],row["compile"]["stderr"][:260],row["run"],flush=True)
