import m_log as g2_log,os
import json,shutil
from d_probe import OVERLAYS, RUN, OUT, compiler, run, probe
from acquire import DATA
RUN=DATA/"m/probes"
RUN.mkdir(exist_ok=True)
compiler_original=compiler
run_original=run
def compiler(group,args,test=RUN,**kw): return compiler_original(group,args,test,**kw)
def run(args,test=RUN,**kw): return run_original(args,test,**kw)
name="e-flat-range-moves.cpp"
shutil.copy2(OUT/name,RUN/name)
rows=[]
for group in ("S1","L2F5"):
    OVERLAYS[group]=DATA/("e/release-headers" if group=="S1" else "m/headers")/group
    for mode in ("gnu++23","gnu++2c"):
        for debug in (False,True):
            probe.admit()
            flags=["-std="+mode,*(["-D_GLIBCXX_DEBUG"] if debug else [])]
            c=compiler(group,[*flags,name,"-o","e-flat-moves"])
            r=run(["/test/e-flat-moves"]) if c["rc"]==0 else None
            rows.append({"group":group,"mode":mode,"debug":debug,"compile":c,"run":r})
            print(group,mode,debug,c["rc"],r and r["rc"],flush=True)
(OUT/"m-flat-range-moves.json").write_text(json.dumps(g2_log.clean(rows),indent=2)+"\n")
