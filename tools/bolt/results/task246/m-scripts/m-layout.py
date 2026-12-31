import m_log as g2_log,os
"""Check the 18 established layouts and the five new C++23 layouts."""
import json
from pathlib import Path
import shutil, subprocess as sp
from acquire import DATA, OUT
from d_probe import OVERLAYS, compiler, probe
from e_overlay import overlay

RUN=DATA/"m/layout"
RUN.mkdir(exist_ok=True)
arm_root=DATA/"d/arm/root"
arm_source=next(arm_root.glob("usr/lib/gcc/*/14.2.0/include/c++"))
qemu=shutil.which("qemu-arm-static")
modes=("gnu++17","gnu++23")
groups={"R":"base","S1":"S1","L1F5":"refs/verify/g5-l1","L1F5opt":"refs/verify/g5-opt","L2F5opt":"refs/verify/g5-l2opt","L2F5":"refs/verify/g5-l2"}
source=(probe.PROBES/"layout.cpp").read_text().replace("TYPES(DECLARE)","""TYPES(DECLARE)
#ifdef STAGE1_LAYOUT
#include <flat_map>
#include <flat_set>
#include <mdspan>
DECLARE(flat_map, std::flat_map<int,int>)
DECLARE(flat_multimap, std::flat_multimap<int,int>)
DECLARE(flat_set, std::flat_set<int>)
DECLARE(flat_multiset, std::flat_multiset<int>)
DECLARE(mdspan, std::mdspan<int,std::extents<unsigned,2,std::dynamic_extent>>)
#endif""")
(RUN/"layout.cpp").write_text(source)
recipe=json.loads((OUT/"d-armv7l.json").read_text())["commands"]
layouts={}
records=[]

def execute(arch,group,mode,extra):
    target=RUN/f"{arch}-{group}-{mode}.o"
    probe.admit()
    if arch=="x86_64":
        result=compiler(group,["-std="+mode,"-g","-fno-eliminate-unused-debug-types",*extra,
                               "-c","layout.cpp","-o",target.name],RUN)
        records.append({"group":group,"arch":arch,"mode":mode,**result})
        if result["rc"]: return {}
    else:
        prefix=DATA/"m/headers-arm"/group
        if group!="R":
            overlay(groups[group],prefix,arm_source)
        mounts=[] if group=="R" else ["--ro-bind",str(prefix),"/"+arm_source.relative_to(arm_root).as_posix()]
        root=["bwrap","--unshare-net","--die-with-parent","--ro-bind",str(arm_root),"/",
              "--ro-bind",qemu,"/qemu-arm-static","--dev","/dev","--proc","/proc",
              "--bind",str(RUN),"/test","--chdir","/test","--setenv","LC_ALL","C",*mounts,"/qemu-arm-static"]
        start=modes.index(mode)*3
        cc=recipe[start+1]["args"].copy()
        assembler=recipe[start+2]["args"].copy()
        cc[-1]="/test/"+target.with_suffix(".s").name
        cc=[cc[0],*extra,*cc[1:]]
        assembler[-1]=cc[-1]
        assembler[assembler.index("-o")+1]=target.name
        for argv in (cc,assembler):
            probe.admit()
            r=sp.run([*root,*argv],capture_output=True,text=True,timeout=120)
            print(r.stdout,r.stderr)
            records.append({"group":group,"arch":arch,"mode":mode,"argv":argv,"rc":r.returncode})
            if r.returncode: return {}
    return probe.dwarf_layout(target)

for group in groups:
    if group!="R":
        OVERLAYS[group]=DATA/("e/release-headers" if group=="S1" else "m/headers")/group
    for arch in ("x86_64","armv7l"):
        for mode in modes:
            extra=["-DSTAGE1_LAYOUT"] if group.startswith(("S1","L2F5")) and mode=="gnu++23" else []
            layouts[arch,group,mode]=execute(arch,group,mode,extra)
            print(arch,group,mode,len(layouts[arch,group,mode]),flush=True)
assert all(len(layouts[a,g,m])==(23 if g.startswith(("S1","L2F5")) and m=="gnu++23" else 18)
           for a in ("x86_64","armv7l") for g in groups for m in modes)
checks={}
for arch in ("x86_64","armv7l"):
    for mode in modes:
        base=layouts[arch,"R",mode]
        for group in ("S1","L1F5","L2F5","L1F5opt","L2F5opt"):
            row=layouts[arch,group,mode]
            checks[f"{arch}-{mode}-R-{group}"]=all(row[k]==v for k,v in base.items())
        checks[f"{arch}-{mode}-S1-L2F5"]=layouts[arch,"S1",mode]==layouts[arch,"L2F5",mode]
(OUT/"m-layouts.json").write_text(json.dumps(g2_log.clean({"checks":checks,"records":records,"layouts":{"-".join(k):v for k,v in layouts.items()}}),indent=2)+"\n")
