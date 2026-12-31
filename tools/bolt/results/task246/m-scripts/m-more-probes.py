import m_log as g2_log,os
"""Run broad language probes and mixed-header ASan in the R runtime root."""
import json, shutil
from d_probe import RUN, OUT, OVERLAYS, compiler, run, probe
from acquire import DATA
RUN=DATA/"m/probes"
RUN.mkdir(exist_ok=True)
compiler_original=compiler
run_original=run
def compiler(group,args,test=RUN,**kw): return compiler_original(group,args,test,**kw)
def run(args,test=RUN,**kw): return run_original(args,test,**kw)

RUN.mkdir(exist_ok=True)
for filename in ("mixed.hpp","mixed-caller.cpp","mixed-callee.cpp"):
    shutil.copy2(probe.PROBES/filename,RUN/filename)
shutil.copy2(OUT/"d-from-range.cpp",RUN/"from-range.cpp")
(RUN/"legacy.cpp").write_text("""
#include <algorithm>
#include <deque>
#include <list>
#include <map>
#include <string>
#include <vector>
int main() {
  std::string text("ok");
  std::vector<int> v(3,2);
  std::deque<int> d(v.begin(),v.end());
  std::list<int> l(d.begin(),d.end());
  std::map<int,int> m;
  m[1] = l.front();
  std::stable_sort(v.begin(),v.end());
  return text != "ok" || m[1] != 2 || v[0] != 2;
}
""")
entries=[]
for group in ("S1","L1F5","L2F5"):
    OVERLAYS[group]=DATA/("e/release-headers" if group=="S1" else "m/headers")/group
    for mode in ("gnu++98","gnu++11","gnu++17","gnu++20","gnu++23","gnu++2c"):
        for debug in (False,True):
            probe.admit()
            flags=["-std="+mode,* (["-D_GLIBCXX_DEBUG"] if debug else [])]
            if mode in ("gnu++23","gnu++2c"):
                args=[*flags,"-DEXPECT_RANGE","from-range.cpp","-o","e-general"]
            elif mode in ("gnu++17","gnu++20"):
                args=[*flags,"from-range.cpp","-o","e-general"]
            else:
                args=[*flags,"legacy.cpp","-o","e-general"]
            row=compiler(group,args)
            outcome=run(["/test/e-general"]) if row["rc"]==0 else None
            entries.append({"type":"mode","group":group,"mode":mode,"debug":debug,"compile":row,"run":outcome})
    flags=["-std=gnu++23","-O1","-g","-fsanitize=address","-fno-omit-frame-pointer",
           "-fsized-deallocation","-no-pie"]
    for caller,callee in (("R",group),(group,"R")):
        probe.admit()
        a=compiler(caller,[*flags,"-c","mixed-caller.cpp","-o","e-caller.o"])
        b=compiler(callee,[*flags,"-c","mixed-callee.cpp","-o","e-callee.o"])
        link=compiler("R",[*flags,"e-caller.o","e-callee.o","-o","e-mixed"]) if a["rc"]==b["rc"]==0 else None
        result=run(["/test/e-mixed"],extra=("--setenv","ASAN_OPTIONS","detect_leaks=0")) if link and link["rc"]==0 else None
        entries.append({"type":"mixed","group":group,"caller":caller,"callee":callee,
                        "compile":[a,b],"link":link,"run":result})
(OUT/"m-modes-and-asan.json").write_text(json.dumps(g2_log.clean(entries),indent=2)+"\n")
for row in entries:
    if not row["run"] or row["run"]["rc"]:
        print("FAILED",row["type"],row["group"],row.get("mode"),row.get("debug"),flush=True)
print("Completed",len(entries),flush=True)
