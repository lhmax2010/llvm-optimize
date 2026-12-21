"""Replay Google's BOLT policy on the frozen E3 ELF and profile."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys

from common import evidence, keep, root, run, save, sha, source, work, workspace

name = "L3b"
exp = work / "e5"
exp.mkdir(exist_ok=True)
helper_path = source / "packaging/clang-bolt-helper.py"
spec = importlib.util.spec_from_file_location("published_helper", helper_path)
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
bolt = workspace / "archive/keep-196/tools/D/llvm-bolt"
google = ["-reorder-blocks=ext-tsp", "-reorder-functions=hfsort+", "-split-functions",
          "-split-all-cold", "-split-eh", "-dyno-stats", "-icf=1", "-use-gnu-stack", "-use-old-text"]
safeguards = ["--thread-count=1", "-stale-threshold=5"]


def capture(argv, path):
    result = sp.run([str(arg) for arg in argv], stdout=sp.PIPE, stderr=sp.STDOUT,
                    text=True, timeout=1800)
    path.write_text(result.stdout)
    return {"argv": [str(arg) for arg in argv], "status": result.returncode, "output": result.stdout}


def rewrite(options, name, reference=None, profile=None):
    original = keep / "L3-clang-with-relocs" if reference is None else Path(reference)
    data = keep / "E3-clang.fdata" if profile is None else Path(profile)
    prestrip = exp / f"{name}.prestrip"
    output = exp / f"{name}.clang"
    version = run(bolt, "--version", capture_output=True, text=True).stdout
    helper.certified_version(version)
    argv = [bolt, original, "-o", prestrip, "-data", data, *options]
    info = capture(argv, evidence / f"{name}-bolt.log")
    print(f"{name} llvm-bolt returned {info['status']}", flush=True)
    if info["status"]:
        raise RuntimeError(f"{name} llvm-bolt failed, see {name}-bolt.log")
    counts = helper.match_counts(info["output"], argv, True, True)
    output.unlink(missing_ok=True)
    shutil.copy2(prestrip, output)
    strip_cmd = ["bwrap", "--unshare-user", "--unshare-pid", "--unshare-net", "--die-with-parent",
                 "--ro-bind", root, "/", "--bind", exp, "/experiment", "--dev", "/dev",
                 "--proc", "/proc", "--chdir", "/experiment", "--",
                 "/usr/bin/llvm-strip", "--strip-all", "/experiment/" + output.name]
    strip = capture(strip_cmd, evidence / f"{name}-strip.txt")
    if strip["status"]:
        raise RuntimeError(f"{name} llvm-strip failed, see {name}-strip.txt")
    validated = helper.verify_strip_layout(prestrip, output)
    record = {"argv": info["argv"], "tool_sha256": sha(bolt), "tool_version": version,
              "profile_sha256": sha(data), "input_sha256": sha(original), "counts": counts,
              "elf_sha256": sha(output), "bytes": output.stat().st_size, "strip": validated,
              "L3_bytes": (keep / "L3-clang").stat().st_size}
    save(f"{name}-rewrite.json", record)
    print(f"{name} stale and strip gates passed: {counts}", flush=True)
    return output, record


def accel_gate(output, name):
    checker = workspace / "archive/task232/local/qemu/packaging/check-elf-phdr.py"
    replay = workspace / "archive/task232/local/replay"
    records = []
    for label, release, binary in (("legacy", "0.16.1-1.13", "T-after-patchelf"),
                                   ("fixed", "0.16.1-2.2", "D-fixed-QB-patchelf")):
        tool = replay / binary
        target = exp / f"{name}-{label}.accel"
        shutil.copy2(output, target)
        rewrite = capture([tool, "--set-interpreter", "/emul/usr/lib64/ld-linux-x86-64.so.2", target],
                          evidence / f"{name}-{label}-patchelf.txt")
        phdr = capture([sys.executable, "-B", checker, target], evidence / f"{name}-{label}-phdr.txt")
        rows = run("readelf", "-hW", "-lW", target, capture_output=True, text=True).stdout
        (evidence / f"{name}-{label}-readelf.txt").write_text("\n".join(line.rstrip() for line in rows.splitlines())+"\n")
        records.append({"role": label, "rpm_release": release, "tool_sha256": sha(tool),
                        "before_sha256": sha(output), "after_sha256": sha(target),
                        "rewrite": rewrite, "phdr": phdr, "pass": not (rewrite["status"] or phdr["status"])})
        print(phdr["output"].strip(), flush=True)
    save(f"{name}-phdr.json", records)
    if not all(row["pass"] for row in records):
        raise RuntimeError(f"{name} failed the required PHDR mapping check: "
                           + ", ".join(row["role"] for row in records if not row["pass"]))


if __name__ == "__main__":
    save("bolt-option-comparison.json", {"google": google, "published": helper.OPTIONS,
         "E5_execution_safeguards": safeguards,
         "google_training": "instrument Clang then use it for the Sema.cpp Ninja object; merge per-PID fdata",
         "E3_training": "instrument Clang then use it for 23 frozen Tizen TUs and 15 independent Chromium TUs",
         "frozen_replay_bolt_sha256": sha(bolt),
         "L3_original_bolt_sha256": "2f0c55d48d0cd00abf677e40de9e6c254163bd026e71b5d0e950aa5529de3093"})
    output, _ = rewrite([*google, *safeguards], name)
    accel_gate(output, name)
    control, _ = rewrite(helper.OPTIONS, "L3-replay")
    save("same-tool-control.json", {"candidate": sha(output), "same_tool_original_options": sha(control),
         "frozen_L3": sha(keep / "L3-clang"), "bitwise_control_match": sha(control) == sha(keep / "L3-clang")})
