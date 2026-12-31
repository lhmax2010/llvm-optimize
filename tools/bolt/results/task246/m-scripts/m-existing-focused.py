import m_log as g2_log,os
import json, shutil
from d_probe import OVERLAYS, RUN, OUT, compiler, probe, run
from acquire import DATA
RUN=DATA/"m/probes"
RUN.mkdir(exist_ok=True)
compiler_original=compiler
run_original=run
def compiler(group,args,test=RUN,**kw): return compiler_original(group,args,test,**kw)
def run(args,test=RUN,**kw): return run_original(args,test,**kw)
cases=[
    ("d-unordered-multi.cpp", [("gnu++11",[]),("gnu++17",[]),("gnu++23",[])]),
    ("d-uninitialized-fill.cpp", [("gnu++98",[]),("gnu++11",[]),("gnu++17",[])]),
    ("d-ctad.cpp", [("gnu++23",[]),("gnu++2c",[])]),
    ("d-deque-insert.cpp", [("gnu++23",[]),("gnu++23",["-DINPUT_ONLY"])]),
    ("d-header-diagnostics.cpp", [("gnu++20",[]),("gnu++23",[]),("gnu++2c",[])])]
rows=[]
for group in ("L1F5","L2F5"):
    OVERLAYS[group]=DATA/("e/release-headers" if group=="S1" else "m/headers")/group
    for file,variants in cases:
        shutil.copy2(OUT/file,RUN/file)
        for mode,defines in variants:
            probe.admit()
            warning=file=="d-header-diagnostics.cpp"
            flags=["-Werror=pedantic","-fsyntax-only"] if warning else ["-o","e-original"]
            row=compiler(group,["-std="+mode,*defines,*flags,file],RUN)
            outcome=run(["/test/e-original"],RUN) if not warning and row["rc"]==0 else None
            success=(row["rc"]!=0 and "[-Werror=pedantic]" in row["stderr"]) if warning else bool(outcome and outcome["rc"]==0)
            rows.append({"group":group,"source":file,"mode":mode,"options":defines,
                         "compile":row,"run":outcome,"status":"PASS" if success else "FAIL"})
(OUT/"m-existing-focused.json").write_text(json.dumps(g2_log.clean(rows),indent=2)+"\n")
print(len(rows),sum(row["status"]=="PASS" for row in rows),flush=True)
