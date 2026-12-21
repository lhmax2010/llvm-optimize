"""Run the fixed Chromium Ninja build when the disk budget admits it."""
import argparse
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess as sp
import time

from common import evidence, free, old, run, save, work, workspace
from measure import bench, candidate

profile = workspace/"archive/task237/local"
revisions = {"G":"d51652eb47a2e10766135ae5bc6e4e3df2304a34",
             "T":"1724232c54a704e69fbc7e321d81f5cd5deaac23"}
builddir="/home/abuild/rpmbuild/BUILD/chromium-efl-1.1.144"
out="out.chrome.tz_v11.0.standard.x86_64"
cpus=list(range(1,8))


def parse_timing(timing):
    compile_line=next(line for line in timing.splitlines() if line.startswith("TYPE COMPILE_O"))
    result={key:int(value) for key,value in re.findall(r"(\w+)=(\d+)",compile_line)}
    required={"libchromium-impl.so":"main_library_ms","chrome_tizen":"browser_link_ms"}
    for line in timing.splitlines():
        if not line.startswith(("TOP_LINK ","REQUIRED_LINK ")):
            continue
        path=Path(json.loads(line.partition(" output=")[2])).name
        if path in required:
            result[required[path]]=int(re.search(r"\bduration_ms=(\d+)",line)[1])
    return result


def build(variant,label,serial):
    # Both variants use the same verified dependency inventory and launch
    # from separate trees. T alone replaces the system Clang executable.
    local=work/f"full-{serial}-{variant}"
    local.mkdir()
    tree=local/"chromium"
    run("git","clone","--shared","--no-checkout","--no-tags",old/"chromium",tree)
    run("git","-C",tree,"checkout","--detach",revisions[variant])
    (local/"inputs").mkdir()
    launcher=["taskset","-c","1-7","bwrap","--unshare-net","--die-with-parent",
              "--ro-bind",profile/"sysroot","/","--bind",tree,builddir,
              "--bind",local/"inputs","/experiment","--proc","/proc","--dev","/dev",
              "--tmpfs","/tmp","--chdir",builddir,"--setenv","PATH",
              f"/usr/local/bin:/bin:/usr/bin:/usr/local/sbin:{builddir}/third_party/node/linux/node-linux-x64/bin",
              "--setenv","BUILD_ARCH","x86_64","--setenv","GN_GENERATOR_OUTPUT",f"{builddir}/{out}",
              "--setenv","PYTHON_CPU_COUNT","6","--setenv","PYTHONIOENCODING","utf-8","--setenv","LC_ALL","C"]
    if variant=="T":
        candidate(label)
        launcher+=["--ro-bind",bench.compilers[label],"/usr/bin/clang-22"]
    gn=json.loads((profile/"gn-argv.json").read_text())
    if variant=="G":
        gn["argv"]=[arg for arg in gn["argv"] if not arg.startswith(("use_gbs_clang=","lld_path="))]
    calibration=bench.admit_benchmark(cpus,f"full-{serial}-{variant}")
    before=bench.phase_environment(cpus)
    initial=free()
    start=time.monotonic()
    worker=workspace/"archive/task236/local/1260642/x86_64/chromium.txt"
    command=next(shlex.split(line.partition(" + ")[2]) for line in worker.read_text().splitlines()
                 if " + ninja -j20 -C "+out in line)
    command[1]="-j6"
    status=None
    try:
        with (local/"build.log").open("wb") as log:
            result=sp.run([str(x) for x in [*launcher,"--","/usr/bin/env",
                *(f"{key}={value}" for key,value in gn["exported"].items()),*gn["argv"]]],
                stdout=log,stderr=sp.STDOUT)
            if result.returncode:
                raise RuntimeError(f"Chromium {variant} GN generation failed: {local/'build.log'}")
            result=sp.run([str(x) for x in [*launcher,"--",*command]],stdout=log,stderr=sp.STDOUT)
            status=result.returncode
        output=run("python3","-B",tree/"packaging/ninja-timing.py",tree/out/".ninja_log",
                   "--build-exit",str(status),capture_output=True,text=True).stdout
        (evidence/f"full-{serial}-{variant}-timing.txt").write_text(output)
        elapsed=time.monotonic()-start
        if status or "LOG unavailable" in output or "LOG missing" in output or "TYPE COMPILE_O" not in output:
            raise RuntimeError(f"Chromium {variant} build or timing output failed: {local/'build.log'}")
        save(f"full-{serial}-{variant}.json",{"status":"PASS","variant":variant,
             "candidate":label if variant=="T" else "G","source":revisions[variant],
             "elapsed_seconds":elapsed,"gn":gn["argv"],"ninja":command,
             "calibration":calibration,"environment_before":before,"environment_after":bench.phase_environment(cpus),
             "disk_before":initial,"disk_after":free(),"scope":"GN and full Ninja build; no RPM packaging"})
    finally:
        generated=tree/out
        if generated.is_dir() and generated.resolve().parent==tree:
            try:
                shutil.rmtree(generated)
            except OSError as error:
                print(f"Chromium out cleanup warning: {error}",flush=True)
        try:
            run("git","-C",tree,"sparse-checkout","set","packaging")
        except sp.SubprocessError as error:
            print(f"Chromium source cleanup warning: {error}",flush=True)


def run_full(stage,publish,choice):
    save("full-build-admission.json",{"candidate":choice,"free":free(),"required":180388626432,
             "reason":"按实测余量准入，开始固定快照下的完整 GN/Ninja 对比"})
    publish()
    runs=(("G","01"),("T","02"),("T","03"),("G","04"))
    for variant,serial in runs:
        if not stage(f"chromium-full-{serial}-{variant}","full_plan.py",[variant,choice,serial],memory=16,disk=128):
            return
    result={}
    for variant,serial in runs:
        timing=(evidence/f"full-{serial}-{variant}-timing.txt").read_text()
        parsed=parse_timing(timing)
        result.setdefault(variant,[]).append({**parsed,"serial":serial,
            "wall_seconds":json.loads((evidence/f"full-{serial}-{variant}.json").read_text())["elapsed_seconds"]})
    save("full-comparison.json",result)
    publish()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("variant",choices=list(revisions))
    parser.add_argument("label")
    parser.add_argument("serial")
    a=parser.parse_args()
    build(a.variant,a.label,a.serial)
