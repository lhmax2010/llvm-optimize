"""Run the fixed Chromium Ninja build when the disk budget admits it."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess as sp
import time

from common import evidence, floor, free, gib, old, read, run, save, work, workspace
from measure import bench, candidate

profile = workspace/"archive/task237/local"
revisions = {"G":"d51652eb47a2e10766135ae5bc6e4e3df2304a34",
             "T":"1724232c54a704e69fbc7e321d81f5cd5deaac23"}
builddir="/home/abuild/rpmbuild/BUILD/chromium-efl-1.1.144"
out="out.chrome.tz_v11.0.standard.x86_64"
cpus=list(range(1,8))
peak_gib={"source_checkout":10,"objects_and_generated_files":52,"thinlto_and_link_scratch":17,
          "measurement_margin":9}
peak=sum(peak_gib.values())
disk_gate=floor+peak*gib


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
    gn=read(profile,"gn-argv.json")
    gn["argv"]=[arg for arg in gn["argv"] if not arg.startswith("symbol_level=")]+["symbol_level=0"]
    if variant=="G":
        gn["argv"]=[arg for arg in gn["argv"] if not arg.startswith(("use_gbs_clang=","lld_path="))]
    calibration=bench.admit_benchmark(cpus,f"full-{serial}-{variant}")
    before=bench.phase_environment(cpus)
    initial=free()
    start=time.monotonic()
    command=["ninja","-j6","-C",out,"chrome_tizen"]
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
             "disk_before":initial,"disk_after":free(),
             "scope":"Chromium main target and dependencies, symbol_level=0, no RPM or debuginfo packaging"})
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
    cleanup=workspace/"archive/task242/local/complete.json"
    while not cleanup.is_file():
        time.sleep(60)
    if read(cleanup.parent,cleanup.name)["status"]!="PASS":
        raise ValueError("Task 242 did not verify the retained assets after cleanup")
    available=free()
    enough=available>=disk_gate
    save("full-build-admission.json",{"candidate":choice,"free":available,"required":disk_gate,
         "peak_components_gib":peak_gib,"peak_bytes":peak*gib,"watchdog_bytes":floor,
         "reason":("磁盘准入通过，依次构建 Chromium 主目标" if enough else
                   f"精简构建准入需要 {disk_gate:,} B，实测 {available:,} B，仍差 {disk_gate-available:,} B")})
    publish()
    if not enough:
        return
    runs=(("G","01"),("T","02"),("T","03"),("G","04"))
    result={}
    for variant,serial in runs:
        if serial in ("03","04") and free()<disk_gate:
            break
        if not stage(f"chromium-full-{serial}-{variant}","full_plan.py",[variant,choice,serial],memory=16,disk=peak):
            break
        timing=(evidence/f"full-{serial}-{variant}-timing.txt").read_text()
        parsed=parse_timing(timing)
        result.setdefault(variant,[]).append({**parsed,"serial":serial,
            "wall_seconds":json.loads((evidence/f"full-{serial}-{variant}.json").read_text())["elapsed_seconds"]})
        if set(result)=={"G","T"}:
            save("full-comparison.json",result)
            publish()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("variant",choices=list(revisions))
    parser.add_argument("label")
    parser.add_argument("serial")
    a=parser.parse_args()
    build(a.variant,a.label,a.serial)
