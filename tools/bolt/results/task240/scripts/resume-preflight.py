"""Validate task 240 stage handoffs without configuring or building."""
import hashlib
import json
import lzma
from pathlib import Path
import re
import shutil
import subprocess

import benchmark as bench
from llvm_stage import cmake_options
from prepare import evidence, receipt, revision, root, sha, source, work, workspace
from training import dw, pgo, pgo_handoff

checks = []
planned = {}


def stage(name, inputs, outputs=()):
    for path, producer in inputs:
        path = Path(path)
        exists = path.exists()
        if not exists and planned.get(path) != producer:
            raise FileNotFoundError(f"{name}: {path} missing; expected {producer}")
        checks.append({"stage": name, "path": str(path.relative_to(workspace))
                       if path.is_relative_to(workspace) else str(path),
                       "producer": producer, "exists": exists,
                       "will_be_generated": not exists})
    for path in outputs:
        planned[Path(path)] = name


state = json.loads((evidence / "state.json").read_text())
for name in ("l0", "l0-chromium", "l0-tizen", "l0-gate", "chromium-training", "g1", "g2-g3"):
    if state[name]["status"] != "PASS":
        raise RuntimeError(f"Cannot reuse {name}: {state[name]['status']}")
identity = pgo_handoff()
handoff = json.loads((evidence / "g4-g5-manifest-handoff.json").read_text())
manifest = work / handoff["manifest"]["path"]
data = json.loads(manifest.read_text())
profile = next(r["profdata"] for r in data["profiles"] if r["project"] == "D" and not r["bolt"])
packed = manifest.parent / profile["file"]
with lzma.open(packed, "rb") as stream:
    expanded_sha = hashlib.file_digest(stream, "sha256").hexdigest()
if (identity["profdata"] != handoff["profdata"] or sha(manifest) != handoff["manifest"]["sha256"]
        or expanded_sha != identity["profdata"]["sha256"] or expanded_sha != profile["sha256"]
        or sha(packed) != profile["xz_sha256"] or packed.stat().st_size != profile["xz_bytes"]
        or data["llvm_version"] != "22.1.8"):
    raise ValueError("Manifest asset, compressed file or G3 raw profile identity differs")
if not any("-DLLVM_PROFDATA_FILE=" in flag for flag in cmake_options("pgo", 6)):
    raise ValueError("G4 CMake argv omitted the PGO profile")

assets = source / "mlgo_verify_assets"
stage("g4-g5", [(evidence / "G1.json", "G1"),
    (evidence / "G2-G3.json", "G2/G3"),
    (evidence / "training-plan.json", "G2/G3"),
    (dw / "E3-clang.profdata", "G3 merge"),
    (manifest, "G4 manifest-only"),
    (packed, "G4 manifest-only"),
    (source / "llvm/CMakeLists.txt", "pinned LLVM tree"),
    (source / "packaging/clang-bolt-helper.py", "pinned LLVM tree"),
    (source / "packaging/llvm-profiles.manifest", "pinned LLVM tree"),
    (root / "usr/bin/clang++", "snapshot bootstrap"),
    (root / "usr/bin/cmake", "snapshot bootstrap"),
    (root / "usr/bin/ninja", "snapshot bootstrap"),
    (root / "usr/bin/ld.lld", "snapshot bootstrap"),
    (assets / "mlgo_sysroot", "LLVM preparation"),
    *[(assets / name, "LLVM preparation") for name in ("InlinerSizeModel.h", "InlinerSizeModel.o",
                                                       "RegAllocEvictModel.h", "RegAllocEvictModel.o")]],
    [pgo / name for name in ("build.ninja", "pgo-profiles/state.json", "pgo-profiles/clang.profdata",
                             "experiment-link.original", "experiment-clang-relocs", "bin/llvm-bolt",
                             "bin/llvm-strip", "bin/merge-fdata")])

plan = json.loads((evidence / "training-plan.json").read_text())
stage("g6-g7", [(pgo / name, "g4-g5") for name in
    ("pgo-profiles/state.json", "pgo-profiles/clang.profdata", "experiment-clang-relocs",
     "bin/llvm-bolt", "bin/llvm-strip", "bin/merge-fdata")] +
    [(manifest, "G4 manifest-only"), (packed, "G4 manifest-only"),
     (root / "experiment", "private root preparation"), (dw / "current-input", "G2 preparation"),
     (dw / "warning_suppression.txt", "G2 preparation"),
     (dw / "projects/D/sysroots/armv7l", "G2 preparation"),
     (dw / "projects/D/sysroots/aarch64", "G2 preparation"),
     (workspace / "archive/keep-196/tools/D/libbolt_rt_instr.a", "frozen D runtime"),
     *[(Path(row["path"]), "G2/G3 verified training inputs") for row in plan]],
    [dw / "clang-instrumented", dw / "E3-clang.fdata", pgo / "pgo-profiles/clang.fdata",
     manifest.parent / "D-clang.fdata.xz", bench.compilers["L3"], evidence / "L3-compiler.json",
     evidence / "E3-final-manifest.json"])

bench.verified("G", bench.compilers["G"])
bench.verified("L0", bench.compilers["L0"])
common = [(bench.loader, "frozen runtime"), *[(Path(p), "frozen runtime") for p in bench.runtime.split(":")],
          (bench.compilers["L0"], "L0"), (evidence / "L0-compiler.json", "L0"),
          (bench.compilers["L3"], "g6-g7"), (evidence / "L3-compiler.json", "g6-g7"),
          (bench.tizen, "229 calibration input manifest"),
          (Path(shutil.which("taskset") or "/missing/taskset"), "host tooling"),
          (Path("/proc/stat"), "kernel per-core counters")]
tizen = json.loads(bench.tizen.read_text())
chromium = bench.old / "chromium-inputs.json"
summaries = []
for phase, suite, core_count, variants, manifest_path, inputs in (
    ("chromium-single", "chromium", 1, "G-L0-L3", chromium, json.loads(chromium.read_text())),
    ("chromium-dual", "chromium", 2, "G-L0-L3", chromium, json.loads(chromium.read_text())),
    ("tizen30", "tizen30", 1, "L0-L3", bench.tizen, tizen["single_inputs"]),
    ("tizen177", "tizen177", 7, "L0-L3", bench.tizen, tizen["inputs"]),
):
    ref = evidence / f"{suite}-{core_count}core-{variants}/summary.json"
    extra = ([(bench.compilers["G"], "fixed Chromium compiler"),
              (bench.old / "sysroot", "237 Chromium setup"),
              (bench.old / "chromium/build/config/warning_suppression.txt", "237 Chromium setup")]
             if suite == "chromium" else [])
    measured = inputs + tizen["single_inputs"]
    stage(phase, [*common, *extra, (manifest_path, "frozen suite manifest"),
                  *[(Path(p), "frozen benchmark or calibration input")
                    for p in sorted({r["path"] for r in measured})]], [ref])
    for row in measured:
        if sha(Path(row["path"])) != row["sha256"]:
            raise ValueError(f"Changed frozen input: {row['id']}")
    summaries.append((ref, phase))

ranking = workspace / "archive/task237/report/tools/bolt/results/task237/chromium-g-warmup-ranking.tsv"
blink = next(row for row in json.loads(chromium.read_text()) if row["id"] == "blink-07")
stage("trace", [*common, (ranking, "237 baseline"),
                (chromium, "frozen Chromium manifest"), (Path(blink["path"]), "237 baseline"),
                (bench.compilers["G"], "fixed Chromium compiler")], [evidence / "blink-time-trace.json"])
stage("e3-summary", summaries, [evidence / "E3-result.json"])
compare = (work / "compare.py").read_text()
for ref, phase in summaries:
    suite, mode, order = ref.parent.name.split("-", 2)
    if f'result("{suite}", {mode.removesuffix("core")}, "{order}"' not in compare:
        raise ValueError(f"Summarizer has no producer path for {phase}: {ref}")

repo = work / "chromium"
commits = ("d51652eb47a2e10766135ae5bc6e4e3df2304a34", "1724232c54a704e69fbc7e321d81f5cd5deaac23")
for commit in commits:
    subprocess.run(["git", "-C", repo, "cat-file", "-e", f"{commit}:packaging/chromium-efl.spec"], check=True)
stage("full-admission", [(evidence / "E3-result.json", "e3-summary"), (repo / ".git", "fixed Chromium checkout"),
                         (Path(shutil.which("gbs") or "/missing/gbs"), "host tooling")])
stage("l3-rpm (conditional)", [(evidence / "E3-final-manifest.json", "g6-g7"),
                               (manifest.parent / "D-clang.fdata.xz", "g6-g7"),
                               (packed, "G4 manifest-only")],
      [work / "l3-llvm-overlay/repodata/repomd.xml", evidence / "l3-rpms.json"])
for name, variant, serial in (("full-g1", "G", "01"), ("full-t1", "T", "02"),
                              ("full-t2", "T", "03"), ("full-g2", "G", "04")):
    deps = [(evidence / "E3-result.json", "e3-summary"), (repo / ".git", "fixed Chromium checkout")]
    if variant == "T":
        deps.append((work / "l3-llvm-overlay/repodata/repomd.xml", "l3-rpm (conditional)"))
    stage(name, deps, [evidence / f"full-{serial}-{variant}.json", evidence / f"full-{serial}-{variant}-timing.txt"])
receipt("resume-static-preflight.json", {"status": "PASS", "source": revision, "checks": checks,
        "G4_profile": identity["profdata"], "manifest_sha256": handoff["manifest"]["sha256"],
        "policy": "Static file and producer checks only; no compiler, CMake, Ninja or GBS build was run."})
table = ["阶段\t当前状态\t生成者\t路径"]
for row in checks:
    table.append("\t".join((row["stage"], "已存在" if row["exists"] else "待上游生成", row["producer"], row["path"])))
(evidence / "resume-handoffs.tsv").write_text("\n".join(table) + "\n")
print(f"PASS: {len(checks)} static path checks; profile {identity['profdata']['sha256']}")
