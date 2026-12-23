"""Measure Chromium's main target in the frozen Base-Dev runtime."""
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import time

from shared import free, load, old, phases, root, run, save, sha, t240, work
from timing import bench, fixed, setup
from full_plan import builddir, out, parse_timing, peak_gib, revisions, disk_gate

evidence=phases[245]
profile=root/"archive/task237/local"
cpus=list(range(1,8))

def build(variant,serial):
    setup(245)
    selector="G" if variant=="G" else "L3b"
    compiler_hash=bench.verified(selector,fixed[selector])
    while free()<disk_gate:
        print(f"Chromium disk admission changed. Available {free()} B, required {disk_gate} B.",flush=True)
        time.sleep(600)
    run_dir=work/f"full-{serial}-{variant}"
    if run_dir.exists():
        run_dir=work/f"full-{serial}-{variant}-{time.time_ns()}"
    run_dir.mkdir()
    tree=run_dir/"chromium"
    run("git","-c","gc.auto=0","-c","maintenance.auto=false","clone","--shared","--no-checkout",
        "--no-tags",t240/"chromium",tree)
    run("git","-C",tree,"checkout","--detach",revisions[variant])
    gn=load(profile/"gn-argv.json")
    argv=[arg for arg in gn["argv"] if not arg.startswith("symbol_level=")]+["symbol_level=0"]
    if variant=="G":
        argv=[arg for arg in argv if not arg.startswith(("use_gbs_clang=","lld_path="))]
        google=tree/"third_party/llvm-build/Release+Asserts/bin/clang"
        if sha(google)!=compiler_hash:
            raise ValueError("The bundled Chromium compiler differs from the pinned G")
    launcher=["taskset","-c","1-7","bwrap","--unshare-net","--die-with-parent",
              "--ro-bind",profile/"sysroot","/","--bind",tree,builddir,"--proc","/proc",
              "--dev","/dev","--tmpfs","/tmp","--chdir",builddir,"--setenv","PATH",
              f"/usr/local/bin:/bin:/usr/bin:/usr/local/sbin:{builddir}/third_party/node/linux/node-linux-x64/bin",
              "--setenv","BUILD_ARCH","x86_64","--setenv","GN_GENERATOR_OUTPUT",f"{builddir}/{out}",
              "--setenv","PYTHON_CPU_COUNT","6","--setenv","PYTHONIOENCODING","utf-8",
              "--setenv","LC_ALL","C"]
    if variant=="T":
        launcher+=["--ro-bind",fixed["L3b"],"/usr/bin/clang-22"]
    ninja=["/usr/bin/ninja","-j6","-C",out,"chrome_tizen"]
    stamp=f"full-{serial}-{variant}"
    receipt=evidence/f"{stamp}.json"
    log=run_dir/"build.log"
    record={}
    try:
        calibration=bench.admit_benchmark(cpus,stamp)
        before=bench.phase_environment(cpus)
        initial_glibc=bench.glibc_ticks()
        started=time.monotonic()
        with log.open("wb") as stream:
            subprocess_args=[*launcher,"--","/usr/bin/env",
               *(f"{key}={val}" for key,val in gn["exported"].items()),*argv]
            run(*subprocess_args,stdout=stream,stderr=sp.STDOUT)
            ninja_start=time.monotonic()
            run(*launcher,"--",*ninja,stdout=stream,stderr=sp.STDOUT)
        done=time.monotonic()
        after=bench.phase_environment(cpus)
        detection=bench.glibc_on_cores(initial_glibc,bench.glibc_ticks(),cpus)
        governor={str(cpu):[state["cpus"][cpu]["scaling_governor"] for state in (before,after)] for cpu in cpus}
        record={"status":"PASS","variant":selector,"revision":revisions[variant],"compiler_sha256":compiler_hash,
                "gn":argv,"ninja":ninja,"calibration":calibration,"seconds":done-started,
                "gn_seconds":ninja_start-started,"ninja_seconds":done-ninja_start,
                "before":before,"after":after,"governors":governor,"glibc_during":detection,
                "controlled":not detection and all(value==["performance","performance"] for value in governor.values()),
                "raw_log":str(log),"log_sha256":sha(log)}
        try:
            timing=run(sys.executable,"-B",tree/"packaging/ninja-timing.py",tree/out/".ninja_log",
                       "--build-exit","0",capture_output=True,text=True).stdout
            (evidence/f"{stamp}-ninja-timing.txt").write_text(timing)
            record["totals"]=parse_timing(timing)
        except (OSError,ValueError,StopIteration,sp.SubprocessError) as error:
            record["timing_warning"]=str(error)
            print(f"Timing collection warning: {error}",flush=True)
        save(receipt,record)
    except sp.CalledProcessError as error:
        tail=log.read_text(errors="replace").splitlines()[-80:] if log.is_file() else []
        save(evidence/f"{stamp}-failure.json",{"tail":tail,"returncode":error.returncode,"log":str(log)})
        first=next((line for line in tail if "error" in line.lower()),"see saved log")
        raise RuntimeError(f"{selector} Chromium build: {first}") from error
    finally:
        generated=tree/out
        if generated.is_dir() and generated.resolve().parent==tree:
            try:
                shutil.rmtree(generated)
            except OSError as error:
                print(f"Chromium output cleanup warning: {error}",flush=True)
        try:
            run("git","-C",tree,"sparse-checkout","set","packaging",
                stdout=sp.DEVNULL,stderr=sp.STDOUT)
        except sp.SubprocessError as error:
            print(f"Chromium Git checkout cleanup warning: {error}",flush=True)

if __name__=="__main__":
    build(*sys.argv[1:])
