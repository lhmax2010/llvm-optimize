import m_log as g2_log,os
import json
import shutil
import sys
from d_probe import compiler, run, RUN, OVERLAYS, probe, OUT
from acquire import DATA
RUN=DATA/"m/probes"
RUN.mkdir(exist_ok=True)
compiler_original=compiler
run_original=run
def compiler(group,args,test=RUN,**kw): return compiler_original(group,args,test,**kw)
def run(args,test=RUN,**kw): return run_original(args,test,**kw)

group=sys.argv[1]
OVERLAYS[group]=DATA/("e/release-headers" if group=="S1" else "m/headers")/group
RUN.mkdir(exist_ok=True)
shutil.copy2(OUT/"e-stage1-probe.cpp",RUN/"e-stage1-probe.cpp")
rows=[]
for mode in ("gnu++23","gnu++2c"):
    for debug in (False,True):
        probe.admit()
        args=[f"-std={mode}",*(["-D_GLIBCXX_DEBUG"] if debug else []),"e-stage1-probe.cpp","-o","e-stage1-probe"]
        built=compiler(group,args)
        result=run(["/test/e-stage1-probe"]) if built["rc"]==0 else None
        rows.append({"mode":mode,"debug":debug,"compile":built,"run":result})
        print(group,mode,debug,built["rc"],result and result["rc"],flush=True)
(OUT/f"m-features-{group}.json").write_text(json.dumps(g2_log.clean(rows),indent=2)+"\n")

if group == "L2F5":
    import runpy
    runpy.run_path("scripts/m-existing-focused.py", run_name="__main__")
