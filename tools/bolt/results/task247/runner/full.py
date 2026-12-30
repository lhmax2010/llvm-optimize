"""Measure Chromium's main target in the frozen Base-Dev runtime."""
import shutil
import subprocess as sp
import sys
import time

from shared import chromium_jobs, free, host, load, phases, root, run, save, sha, work
from timing import bench, fixed, install, setup
from chromium_pair import link_memory_failure, primary
from full_plan import builddir, out, disk_gate
from chromium_validity import LINKS, QB_STEPS, TARGETS, dry_steps, validate_result, validate_steps
from chromium_source import checkout, revisions
from gate_status import worker

evidence=phases[245]
profile=root/"archive/task237/local"


class CalibrationDeferred(Exception):
    pass


def defer_calibration(_):
    raise CalibrationDeferred


def build(variant,serial,jobs_arg,preflight=False):
    setup(245)
    jobs=int(jobs_arg)
    if not 2<=jobs<=6 or variant not in ("G",primary):
        raise ValueError("Invalid Chromium variant or job count")
    cpus=list(range(1,jobs+1))
    if variant==primary:
        proof=load(phases[243]/f"{primary}-compiler.json")
        compiler_path=work/proof["path"]
        compiler_hash=install(primary,compiler_path,proof["sha256"])
    else:
        compiler_hash=bench.verified("G",fixed["G"])
    stamp=f"full-{serial}"
    if not preflight and (free()<disk_gate or chromium_jobs(host()["memory_max"])<jobs):
        print("Chromium resources changed before calibration; returning to queue.",flush=True)
        return 75
    calibration=None
    if not preflight:
        bench.noise_wait=defer_calibration
        try:
            calibration=bench.admit_benchmark(cpus,stamp)
        except CalibrationDeferred:
            return 75
        except RuntimeError as error:
            raise ValueError(f"Chromium build calibration failed: {error}") from error
        if free()<disk_gate or chromium_jobs(host()["memory_max"])<jobs:
            print("Chromium resources changed after calibration; returning to queue.",flush=True)
            return 75
    selector=variant
    variant="G" if variant=="G" else "T"
    run_dir=work/f"full-{serial}-{variant}"
    if run_dir.exists():
        run_dir=work/f"full-{serial}-{variant}-{time.time_ns()}"
    run_dir.mkdir()
    tree=run_dir/"chromium"
    checkout(tree,revisions[variant])
    gn=load(profile/"gn-argv.json")
    argv=[arg for arg in gn["argv"] if not arg.startswith("symbol_level=")]+["symbol_level=0"]
    if variant=="G":
        argv=[arg for arg in argv if not arg.startswith(("use_gbs_clang=","lld_path="))]
        google=tree/"third_party/llvm-build/Release+Asserts/bin/clang"
        if sha(google)!=compiler_hash:
            raise ValueError("The bundled Chromium compiler differs from the pinned G")
    launcher=["taskset","-c",f"1-{jobs}","bwrap","--unshare-net","--die-with-parent",
              "--ro-bind",profile/"sysroot","/","--bind",tree,builddir,"--proc","/proc",
              "--dev","/dev","--tmpfs","/tmp","--chdir",builddir,"--setenv","PATH",
              f"/usr/local/bin:/bin:/usr/bin:/usr/local/sbin:{builddir}/third_party/node/linux/node-linux-x64/bin",
              "--setenv","BUILD_ARCH","x86_64","--setenv","GN_GENERATOR_OUTPUT",f"{builddir}/{out}",
              "--setenv","PYTHON_CPU_COUNT",str(jobs),"--setenv","PYTHONIOENCODING","utf-8",
              "--setenv","LC_ALL","C","--setenv","TMPDIR","/tmp"]
    if variant=="T":
        launcher+=["--ro-bind",compiler_path,"/usr/bin/clang-22"]
    generated=tree/out
    if generated.is_symlink() or generated.resolve().parent!=tree:
        raise ValueError("Unsafe Chromium output path")
    if generated.exists():
        shutil.rmtree(generated)
    generated.mkdir()
    ninja=["/usr/bin/ninja",f"-j{jobs}","-C",out,*TARGETS]
    receipt=evidence/f"{stamp}.json"
    log=phases[244].parent/"logs"/(run_dir.name+"-build.log")
    save(evidence/f"{stamp}-launch.json",{"jobs":jobs,"variant":selector,"log":str(log)})
    stage="gn"
    try:
        before=bench.phase_environment(cpus)
        initial_glibc=bench.glibc_ticks()
        started=time.monotonic()
        with log.open("wb") as stream:
            subprocess_args=[*launcher,"--","/usr/bin/env",
               *(f"{key}={val}" for key,val in gn["exported"].items()),*argv]
            run(*subprocess_args,stdout=stream,stderr=sp.STDOUT)
            if not (generated/"build.ninja").is_file() or (generated/".ninja_log").exists():
                raise ValueError("GN did not produce a fresh Ninja graph")
            dry=run(*launcher,"--",*ninja,"-n",stdout=sp.PIPE,stderr=stream,text=True).stdout
            planned=dry_steps(dry)
            save(evidence/f"{stamp}-graph.json",{"planned_object_steps":planned,"qb_steps":QB_STEPS,
                 "ninja":ninja,"gn":argv,"log":str(log)})
            validate_steps(planned)
            if preflight:
                print(f"{selector} fresh GN graph: {planned} object edges; {len(TARGETS)} explicit targets")
                return 0
            ninja_start=time.monotonic()
            stage="ninja"
            run(*launcher,"--",*ninja,stdout=stream,stderr=sp.STDOUT)
        done=time.monotonic()
        after=bench.phase_environment(cpus)
        detection=bench.glibc_on_cores(initial_glibc,bench.glibc_ticks(),cpus)
        governor={str(cpu):[state["cpus"][cpu]["scaling_governor"] for state in (before,after)] for cpu in cpus}
        record={"status":"PASS","variant":selector,"revision":revisions[variant],"compiler_sha256":compiler_hash,
                "gn":argv,"ninja":ninja,"jobs":jobs,"calibration":calibration,"seconds":done-started,
                "gn_seconds":ninja_start-started,"ninja_seconds":done-ninja_start,
                "before":before,"after":after,"governors":governor,"glibc_during":detection,
                "controlled":not detection and all(value==["performance","performance"] for value in governor.values()),
                "raw_log":str(log),"log_sha256":sha(log),
                "planned_object_steps":planned,"qb_steps":QB_STEPS}
        try:
            timing=run(sys.executable,"-B",tree/"packaging/ninja-timing.py",tree/out/".ninja_log",
                       "--build-exit","0",capture_output=True,text=True).stdout
            (evidence/f"{stamp}-ninja-timing.txt").write_text(timing)
            record["totals"]=validate_result(timing,generated)
            record["validity"]="PASS"
            retained=run_dir/"verified-products"
            retained.mkdir(exist_ok=True)
            links={}
            for name in LINKS:
                src=generated/name
                assert src.resolve().is_relative_to(generated.resolve())
                dest=retained/name
                dest.hardlink_to(src.resolve())
                links[name]=dict(sha256=sha(dest),bytes=dest.stat().st_size)
            record["links"]=links
            shutil.copyfile(generated/".ninja_log",retained/"ninja_log")
            record["ninja_log_sha256"]=sha(retained/"ninja_log")
            record["retained"]=str(retained)
        except (OSError,ValueError,StopIteration,sp.SubprocessError) as error:
            record.update(status="INVALID",validity="FAIL",reason=str(error))
            save(receipt,record)
            raise RuntimeError(f"Invalid Chromium full build: {error}") from error
        save(receipt,record)
    except sp.CalledProcessError as error:
        tail=tail_lines(log)
        for line in tail[-24:]:
            print(line,flush=True)
        save(evidence/f"{stamp}-failure.json",{"status":"INVALID","tail":tail,"returncode":error.returncode,"log":str(log),
             "stage":stage,"jobs":jobs,"link_memory_failure":stage=="ninja" and link_memory_failure(tail)})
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

def tail_lines(path):
    if not path.is_file():
        return []
    with path.open("rb") as stream:
        stream.seek(max(0,path.stat().st_size-256*1024))
        return stream.read().decode(errors="replace").splitlines()[-80:]


if __name__=="__main__":
    args=sys.argv[1:]
    if args[0]=="--preflight":
        sys.exit(worker(lambda *values:build(*values,preflight=True),*args[1:]))
    sys.exit(worker(build,*args))
