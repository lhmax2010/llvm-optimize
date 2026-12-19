"""Build and qualify only the LLVM tools needed by the local Chromium experiment."""
import argparse
import json
import lzma
from pathlib import Path
import shutil
import subprocess as sp
import time

from prepare import argv, evidence, helper, inside, published, receipt, root, run, sandbox, sha, source, work


def command(build, label, *args, output=None):
    log = work / f"{build.name}-{label}.log"
    started = time.monotonic()
    with log.open("wb") as stream:
        if output is None:
            run([*sandbox(f"{inside}/{build.name}"), *args], stdout=stream, stderr=sp.STDOUT)
        else:
            with output.open("wb") as out:
                run([*sandbox(f"{inside}/{build.name}"), *args], stdout=out, stderr=stream)
    print(label, f"{time.monotonic() - started:.2f}s", flush=True)
    return log


def cmake_options(mode, jobs):
    actual = argv()
    config = []
    for item in actual[1:]:
        if item.startswith("-DLLVM_PROFDATA_FILE="):
            if mode != "instrumented":
                config.append("-DLLVM_PROFDATA_FILE=pgo-profiles/clang.profdata")
            continue
        # A repeated -D with bare names can replace the resolved CMake
        # compiler entries with UNINITIALIZED strings. The product Ninja
        # gate needs their absolute paths for its planned runtime probes.
        if item in ("-DCMAKE_C_COMPILER=clang", "-DCMAKE_CXX_COMPILER=clang++"):
            key, tool = item.split("=", 1)
            item = f"{key}:FILEPATH=/usr/bin/{tool}"
        if item.startswith("-DLLVM_PARALLEL_COMPILE_JOBS="):
            item = f"-DLLVM_PARALLEL_COMPILE_JOBS={jobs}"
        elif item.startswith("-DLLVM_PARALLEL_LINK_JOBS="):
            item = "-DLLVM_PARALLEL_LINK_JOBS=1"
        elif item.startswith(("-DCMAKE_EXE_LINKER_FLAGS=", "-DCMAKE_SHARED_LINKER_FLAGS=")):
            item += f" -Wl,--thinlto-jobs={jobs}"
        config.append(item)
    if mode == "instrumented":
        config[-1:-1] = ["-DLLVM_BUILD_INSTRUMENTED=IR", "-DLLVM_VP_COUNTERS_PER_SITE=4"]
    return config


def configure(build, mode, jobs):
    flags = cmake_options(mode, jobs)
    if mode != "instrumented":
        directory = f"{inside}/{build.name}/pgo-profiles"
        flags = [flag.replace("=pgo-profiles/clang.profdata", f"={directory}/clang.profdata")
                 for flag in flags]
    receipt(f"{build.name}-cmake.json", {"argv": ["cmake", *flags], "cwd": f"{inside}/{build.name}"})
    command(build, "configure", "cmake", *flags)


def pgo_args(manifest, bolt=True):
    return [manifest, "D", "--llvm-version", "22.1.8", *(["--with-bolt"] if bolt else [])]


def stage_l0(jobs, only_configure):
    build = source / "build-pgo"
    build.mkdir(exist_ok=True)
    pkg = f"{inside}/packaging"
    manifest = f"{pkg}/llvm-profiles.manifest"
    pwd = f"{inside}/{build.name}"
    command(build, "pgo-prepare", "python3", "-B", helper, "pgo-prepare", *pgo_args(manifest, False)[:2],
            f"{pwd}/pgo-profiles", f"{pkg}/D-clang.profdata.xz", "--llvm-version", "22.1.8",
            "--bolt-profile", f"{pkg}/D-clang.fdata.xz")
    configure(build, "pgo", jobs)
    if not (build / "experiment-reference-compdb.json").exists():
        command(build, "reference-compdb", "ninja", "-t", "compdb", "-x",
                output=build / "experiment-reference-compdb.json")
    if only_configure:
        return
    command(build, "ninja-gate", "python3", "-B", helper, "pgo-check-ninja", pwd, *pgo_args(manifest))
    command(build, "ninja-clang", "ninja", "-d", "keeprsp", "-j", jobs, "clang", "llvm-strip")
    bolt_and_strip(build, jobs, manifest)


def relink(build, jobs, manifest, with_bolt):
    pwd = f"{inside}/{build.name}"
    command(build, "link-command", "ninja", "-t", "commands", "-s", "bin/clang-22",
            output=build / "experiment-link.original")
    command(build, "configure-bolt", "cmake", "-S", "../llvm", "-B", ".",
            "-DLLVM_ENABLE_PROJECTS=clang;lldb;clang-tools-extra;lld;compiler-rt;openmp;bolt",
            "-DBOLT_BUILD_TOOLS=OFF", "-DBOLT_ENABLE_RUNTIME=OFF",
            "-DBOLT_INCLUDE_TESTS=OFF", "-DBOLT_TARGETS_TO_BUILD=X86")
    command(build, "ninja-gate-bolt", "python3", "-B", helper, "pgo-check-ninja", pwd,
            *pgo_args(manifest, with_bolt))
    command(build, "ninja-bolt", "ninja", "-j", jobs, "llvm-bolt")
    for name in ("experiment-clang-relocs", "experiment-clang-relocs.d"):
        (build / name).unlink(missing_ok=True)
    command(build, "replay-prepare", "python3", "-B", helper, "replay", "experiment-link.original",
            f"{pwd}/experiment-clang-relocs", f"{pwd}/experiment-clang-relocs.d", "experiment-replay.sh")
    command(build, "replay", "/bin/sh", "experiment-replay.sh")
    command(build, "strip-debug", "./bin/llvm-strip", "--strip-debug", "experiment-clang-relocs")


def bolt_and_strip(build, jobs, manifest):
    relink(build, jobs, manifest, with_bolt=True)
    qualify(build, manifest, "L0")


def qualify(build, manifest, label):
    pwd = f"{inside}/{build.name}"
    script = (
        "import runpy,sys;"
        "from pathlib import Path;"
        "f=runpy.run_path(sys.argv[1]);"
        "base=Path.cwd();"
        "pgo=f['load_pgo_state'](str(base),sys.argv[2],'D',True,llvm_version='22.1.8');"
        "paired={**pgo['bolt'],'project':pgo['project'],'manifest_sha256':pgo['manifest_sha256']};"
        "f['rewrite'](str(base/'bin/llvm-bolt'),paired['path'],str(base/'experiment-clang-relocs'),"
        "str(base/'experiment-clang-bolt'),str(base/'experiment-rewrite'),paired=paired)"
    )
    command(build, "rewrite", "python3", "-Bc", script, helper, manifest)
    command(build, "strip-all", "python3", "-B", helper, "strip-all", f"{pwd}/bin/llvm-strip",
            f"{pwd}/experiment-clang-bolt", f"{pwd}/experiment-clang-final", f"{pwd}/experiment-strip.json")
    one = (
        "import json,runpy,sys;"
        "f=runpy.run_path(sys.argv[1]);"
        "print(json.dumps(f['verify_strip_layout'](sys.argv[2],sys.argv[3])))"
    )
    log = command(build, "strip-gate", "python3", "-Bc", one, helper, "experiment-clang-bolt", "experiment-clang-final")
    destination = work / "compilers" / label / "clang"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(build / "experiment-clang-final", destination)
    check = json.loads((build / "experiment-rewrite/rewrite-result.json").read_text())
    receipt(f"{label}-compiler.json", {"path": str(destination.relative_to(work)),
            "sha256": sha(destination), "bytes": destination.stat().st_size,
            "rewrite": {key: value for key, value in check.items() if key != "elf"},
            "strip": json.loads(log.read_text())})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, required=True)
    parser.add_argument("--configure-only", action="store_true")
    parser.add_argument("--verify-configure", action="store_true")
    args = parser.parse_args()
    if args.verify_configure:
        build = source / "build-pgo"
        command(build, "ninja-gate-preflight", "python3", "-B", helper, "pgo-check-ninja",
                f"{inside}/{build.name}", *pgo_args(f"{inside}/packaging/llvm-profiles.manifest"))
    else:
        stage_l0(args.jobs, args.configure_only)
