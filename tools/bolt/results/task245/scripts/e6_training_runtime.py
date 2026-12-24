"""Train a private PGO/BOLT pair on the original D corpus plus Chromium."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import lzma
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import xml.etree.ElementTree as ET

from gate_status import CorrectnessGate
from llvm_stage import command, configure, pgo_args, qualify, relink
from prepare import evidence, helper, inside, receipt, root, run, sandbox, sha, source, work, workspace

skills = workspace / "archive/task239/report/tools/skills/tizen-llvm-offline-profile/scripts"
sys.path.insert(0, str(skills))
import prepare_host
import profile_flags

original = json.loads((work / "D-training-original.json").read_text())
ir = source / "build-g1"
pgo = source / "build-l3"
dw = work / "train"
resource_dir = "/usr/lib64/clang/22"


def flags_gate():
    other = source / "build-pgo"
    reference = other / "experiment-reference-compdb.json"
    if not reference.is_file():
        command(other, "reference-compdb", "ninja", "-t", "compdb", "-x", output=reference)
    actual = ir / "experiment-compdb.json"
    command(ir, "compdb", "ninja", "-t", "compdb", "-x", output=actual)
    compdb = [json.loads(x.read_text()) for x in (actual, reference)]
    helperspec = importlib.util.spec_from_file_location("product_bolt_helper", source / "packaging/clang-bolt-helper.py")
    mod = importlib.util.module_from_spec(helperspec)
    helperspec.loader.exec_module(mod)
    check = profile_flags.compare(*compdb, lambda target: mod.pgo_runtime_target(
        target, f"{inside}/{ir.name}", Path(f"{inside}/{ir.name}")))
    receipt("G1-G4-flags.json", check)
    if check["status"] != "PASS":
        raise CorrectnessGate("G1/G4 code-generation flags differ. Correct the instrumented build before training.")


def build_ir(jobs):
    ir.mkdir(exist_ok=True)
    configure(ir, "instrumented", jobs)
    flags_gate()
    log = command(ir, "instrumented-clang", "ninja", "-d", "keeprsp", "-j", jobs, "clang")
    warnings = [line for line in log.read_text(errors="replace").splitlines()
                if "Running out of static counters" in line]
    receipt("G1.json", {"status": "PASS", "static_counter_warnings": warnings,
            "compiler_sha256": sha(ir / "bin/clang-22"), "log_sha256": sha(log)})


def cross_headers(arch):
    sysroot = dw / f"projects/D/sysroots/{arch}"
    headers = sorted(sysroot.glob("usr/lib*/gcc/*/*/include/c++/algorithm"))
    if len(headers) != 1:
        raise ValueError(f"Cannot identify one C++ include tree for {arch}")
    common = headers[0].parent
    targets = [path.parent.parent for path in common.glob("*/bits/c++config.h")]
    if len(targets) != 1:
        raise ValueError(f"Cannot identify one target C++ configuration for {arch}")
    options = []
    for folder in (common, targets[0], common / "backward"):
        if folder.is_dir():
            options.extend(("-isystem", f"/experiment/sysroots/{arch}/{folder.relative_to(sysroot)}"))
    return options


def prepared_rows():
    rows = []
    for info in original:
        tail = info["d"]
        start = next(i for i, arg in enumerate(tail) if arg.startswith("--target="))
        args = tail[start:]
        path = Path(args[args.index("-c") + 1])
        if sha(path) != info["input_sha256"]:
            raise ValueError(f"Original D training input changed: {info['name']}")
        triple = args[0].split("=", 1)[1]
        arch = "armv7l" if triple.startswith("armv7l") else "aarch64"
        flags = [x for x in args[:args.index("-c")] if not x.startswith(("--sysroot=", "-resource-dir="))]
        flags += [f"--sysroot=/experiment/sysroots/{arch}", f"-resource-dir={resource_dir}", "-fintegrated-cc1"]
        if path.suffix == ".cpp":
            flags.extend(cross_headers(arch))
        rows.append(dict(name=info["name"], path=str(path), sha256=info["input_sha256"], flags=flags))
    extra = json.loads((evidence / "chromium-training-inputs.json").read_text())
    holdout = json.loads((workspace / "archive/task237/local/chromium-inputs.json").read_text())
    if {x["source"] for x in extra} & {x["source"] for x in holdout}:
        raise ValueError("Chromium training and benchmark sources overlap")
    for info in extra:
        path = Path(info["path"])
        if sha(path) != info["sha256"]:
            raise ValueError(f"Chromium training input changed: {info['id']}")
        opt = {"--warning-suppression-mappings=../build/config/warning_suppression.txt":
               "--warning-suppression-mappings=/experiment/warning_suppression.txt",
               "--sysroot=../../../../../../": "--sysroot=/"}
        flags = [opt.get(flag, flag) for flag in info["flags"]]
        flags += ["-x", "c++-cpp-output", "-fintegrated-cc1"]
        rows.append(dict(name=info["id"], path=str(path), sha256=info["sha256"], flags=flags))
    if len(rows) != 38:
        raise ValueError(f"Expected 23 historical and 15 new inputs; got {len(rows)}")
    receipt("training-plan.json", rows)
    return rows


def training_namespace(cwd, path):
    binds = ["--bind", dw, "/experiment", "--ro-bind", dw / "projects/D/sysroots", "/experiment/sysroots",
             "--ro-bind", path, "/experiment/current-input"]
    return sandbox(f"{inside}/{cwd}", *binds)


def train_one(mode, index, row, smoke=False):
    label = "smoke" if smoke else f"{index:02d}"
    step = dw / mode / label
    step.mkdir(parents=True, exist_ok=True)
    sentinel = step / "PASS.json"
    if sentinel.is_file():
        existing = json.loads(sentinel.read_text())
        if existing["input_sha256"] != row["sha256"] or any(
                sha(dw / rec["path"]) != rec["sha256"] for rec in existing["profiles"]):
            raise ValueError(f"Checkpoint changed at {mode}/{label}")
        return existing
    exe = f"{inside}/{ir.name}/bin/clang-22" if mode == "ir" else "/experiment/clang-instrumented"
    suffix = Path(row["path"]).suffix
    language = {".ii": "c++-cpp-output", ".i": "cpp-output"}.get(suffix, "c++")
    args = [exe, *row["flags"], "-x", language, "-c", "/experiment/current-input",
            "-o", f"/experiment/{mode}/{label}/input.o"]
    for glob in ("*.profraw", "*.fdata"):
        for path in step.glob(glob):
            path.unlink()
    env = ["env", f"LLVM_PROFILE_FILE=/experiment/{mode}/{label}/%m-%p.profraw"] if mode == "ir" else []
    log = step / "compiler.log"
    with log.open("wb") as stream:
        result = sp.run([*training_namespace(ir.name if mode == "ir" else pgo.name, Path(row["path"])),
                        *env, *args], stdout=stream, stderr=sp.STDOUT)
    if mode == "bolt":
        for path in sorted((dw / "bolt").glob("clang.*.fdata")):
            path.replace(step / path.name)
    ext = "profraw" if mode == "ir" else "fdata"
    samples = [dict(path=str(path.relative_to(dw)), bytes=path.stat().st_size, sha256=sha(path))
               for path in sorted(step.glob(f"*.{ext}"))]
    obj = step / "input.o"
    product = {"sha256": sha(obj), "bytes": obj.stat().st_size} if obj.is_file() else None
    record = {"input": row["name"], "input_sha256": row["sha256"], "mode": mode, "label": label,
              "argv": args, "returncode": result.returncode, "profiles": samples, "object": product,
              "log_sha256": sha(log)}
    obj.unlink(missing_ok=True)
    original_warnings = [line for line in log.read_text(errors="replace").splitlines()
                         if "Running out of static counters" in line]
    if mode == "ir" and original_warnings:
        record["static_counter_warnings"] = original_warnings
        receipt("G2-first-failure.json", record)
        raise CorrectnessGate("Training ran out of static counters. Increase -vp-counters-per-site in the instrumented build and retrain.")
    if result.returncode or not samples or not product:
        receipt(f"{mode}-first-failure.json", record)
        raise RuntimeError(f"{mode} failed at {label}: {log}")
    sentinel.write_text(json.dumps(record, indent=2) + "\n")
    return record


def kernel_headers():
    if (dw / "kernel-headers-ready").exists():
        return
    saved = dw / "projects/D"
    snapshot = "tizen-base-dev_20261214.053025"
    url = prepare_host.snapshot_url("D", snapshot) + "packages/"
    rows = ET.fromstring(gzip.decompress((saved / "primary.xml.gz").read_bytes()))
    result = {}
    for arch in ("armv7l", "aarch64"):
        matches = [row for row in rows if row.findtext("{*}name") == "linux-glibc-devel"
                   and row.findtext("{*}arch") == arch]
        if len(matches) != 1:
            raise ValueError(f"Expected one linux-glibc-devel RPM for {arch}")
        row = matches[0]
        href = row.find("{*}location").get("href")
        checksum = row.find("{*}checksum")
        rpm = saved / "rpms" / Path(href).name
        result[arch] = prepare_host.fetch(url, href, rpm, checksum.text, checksum.get("type"))
        prepare_host.extract_rpm(rpm, saved / "sysroots" / arch)
    receipt("arm-kernel-headers.json", result)
    (dw / "kernel-headers-ready").touch()


def prepare_sysroots():
    dw.mkdir(exist_ok=True)
    (root / "experiment").mkdir(exist_ok=True)
    (dw / "sysroots").mkdir(exist_ok=True)
    (dw / "current-input").touch()
    shutil.copyfile(workspace / "archive/task237/local/chromium/build/config/warning_suppression.txt",
                    dw / "warning_suppression.txt")
    if not (dw / "sysroot-ready").exists():
        snapshot = prepare_host.snapshot_inputs(dw, "D", "tizen-base-dev_20261214.053025", False)
        receipt("arm-training-sysroots.json", snapshot)
        (dw / "sysroot-ready").touch()
    kernel_headers()


def capture_profile(rows):
    train_one("ir", -1, rows[0], smoke=True)
    receipts = [train_one("ir", i, row) for i, row in enumerate(rows)]
    raw = [f"/experiment/{profile['path']}" for record in receipts for profile in record["profiles"]]
    p = dw / "E3-clang.profdata"
    run([*sandbox(f"{inside}/{ir.name}", "--bind", dw, "/experiment"),
         "llvm-profdata", "merge", "-o", f"/experiment/{p.name}", *raw])
    receipt("G2-G3.json", {"training": receipts, "smoke_in_merge": False,
            "profdata": {"bytes": p.stat().st_size, "sha256": sha(p)}})


def pgo_handoff():
    state = json.loads((evidence / "state.json").read_text())
    for name in ("g1", "g2-g3"):
        if state.get(name, {}).get("status") != "PASS":
            raise ValueError(f"Missing successful handoff: {name}")
    g1 = json.loads((evidence / "G1.json").read_text())
    merged = json.loads((evidence / "G2-G3.json").read_text())
    plan = prepared_rows()
    training = merged["training"]
    identities = [(row["input"], row["input_sha256"]) for row in training]
    expected = [(row["name"], row["sha256"]) for row in plan]
    if (g1["status"] != "PASS" or len(training) != 38 or identities != expected
            or merged["smoke_in_merge"] or any(row["returncode"] != 0 or not row["profiles"] for row in training)):
        raise ValueError("G2/G3 training does not match the verified 38-input handoff")
    raw = dw / "E3-clang.profdata"
    identity = {"bytes": raw.stat().st_size, "sha256": sha(raw)}
    if identity != merged["profdata"]:
        raise ValueError("G3 profile identity differs from its PASS receipt")
    return {
        "g1_receipt_sha256": sha(evidence / "G1.json"),
        "g1_compiler_sha256": g1["compiler_sha256"],
        "g2_g3_receipt_sha256": sha(evidence / "G2-G3.json"),
        "training_plan_sha256": sha(evidence / "training-plan.json"),
        "training_count": len(training),
        "historical_inputs": 23, "chromium_inputs": 15,
        "profdata": {"path": str(raw.relative_to(work)), **identity},
    }


def new_manifest(bolt=False):
    identity = pgo_handoff()
    directory = pgo / "experiment-manifest"
    directory.mkdir(parents=True, exist_ok=True)
    doc = json.loads((source / "packaging/llvm-profiles.manifest").read_text())
    if not bolt:
        doc["profiles"] = [row for row in doc["profiles"] if row["project"] != "D" or not row["bolt"]]
    files = [("profdata", "E3-clang.profdata")]
    if bolt:
        files.append(("bolt_profile", "E3-clang.fdata"))
    for key, basename in files:
        raw = dw / basename
        canonical = basename.replace("E3-", "D-") + ".xz"
        compressed = directory / canonical
        if not compressed.is_file():
            temp = compressed.with_suffix(".tmp")
            with raw.open("rb") as source_stream, lzma.open(temp, "wb", preset=6) as target:
                shutil.copyfileobj(source_stream, target)
            temp.replace(compressed)
        raw_sha = sha(raw)
        with lzma.open(compressed, "rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != raw_sha:
                raise ValueError(f"Compressed profile does not match its raw source: {compressed}")
        value = dict(file=compressed.name, bytes=raw.stat().st_size, sha256=raw_sha,
                     xz_bytes=compressed.stat().st_size, xz_sha256=sha(compressed))
        for row in doc["profiles"]:
            if row["project"] == "D" and (key == "profdata" or row["bolt"]):
                row[key] = value
    path = directory / "llvm-profiles.manifest"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(doc, indent=2) + "\n")
    temp.replace(path)
    receipt("E3-final-manifest.json" if bolt else "E3-pgo-manifest.json", doc)
    receipt("g4-g5-manifest-handoff.json" if not bolt else "g6-g7-manifest-handoff.json",
            {**identity, "manifest": {"path": str(path.relative_to(work)), "sha256": sha(path)},
             "source_manifest_sha256": sha(source / "packaging/llvm-profiles.manifest"),
             "D_assets": next(row for row in doc["profiles"] if row["project"] == "D" and row["bolt"] == bolt)})
    return f"{inside}/{pgo.name}/experiment-manifest"


def build_pgo(jobs):
    directory = new_manifest()
    manifest = directory + "/llvm-profiles.manifest"
    cwd = f"{inside}/{pgo.name}"
    command(pgo, "prepare", "python3", "-B", helper, "pgo-prepare", manifest, "D",
            f"{cwd}/pgo-profiles", f"{directory}/D-clang.profdata.xz", "--llvm-version", "22.1.8")
    configure(pgo, "pgo", jobs)
    command(pgo, "ninja-gate", "python3", "-B", helper, "pgo-check-ninja", cwd, *pgo_args(manifest, False))
    command(pgo, "ninja-clang", "ninja", "-d", "keeprsp", "-j", jobs, "clang", "llvm-strip")
    relink(pgo, jobs, manifest, with_bolt=False)
    command(pgo, "merge-fdata-tool", "ninja", "-j", jobs, "merge-fdata")


def capture_bolt(rows):
    saved_runtime = workspace / "archive/keep-196/tools/D/libbolt_rt_instr.a"
    if sha(saved_runtime) != "4d00fc0a9c00913892ef2a3851a44a1c0ba39b695c7c9ca463883f317a9916ff":
        raise ValueError("The retained D instrumentation runtime checksum changed")
    (dw / "bolt").mkdir(exist_ok=True)
    executable = dw / "clang-instrumented"
    temporary = dw / "clang-instrumented.partial"
    if not executable.exists():
        with (dw / "bolt-instrument.log").open("wb") as stream:
            run([*training_namespace(pgo.name, saved_runtime), "./bin/llvm-bolt",
                 "./experiment-clang-relocs", "-instrument", "--thread-count=1",
                 "-runtime-instrumentation-lib=/experiment/current-input",
                 "-instrumentation-file=/experiment/bolt/clang", "-instrumentation-file-append-pid",
                 "-instrumentation-binpath=/experiment/clang-instrumented",
                 "-o", f"/experiment/{temporary.name}"], stdout=stream, stderr=sp.STDOUT)
        temporary.replace(executable)
    receipts = [train_one("bolt", i, row) for i, row in enumerate(rows)]
    raw = [f"/experiment/{profile['path']}" for record in receipts for profile in record["profiles"]]
    p = dw / "E3-clang.fdata"
    temp = p.with_suffix(".partial")
    with temp.open("wb") as stream:
        run([*sandbox(f"{inside}/{pgo.name}", "--bind", dw, "/experiment"), "./bin/merge-fdata", *raw],
            stdout=stream)
    temp.replace(p)
    receipt("G6.json", {"training": receipts, "fdata": {"bytes": p.stat().st_size, "sha256": sha(p)}})
    directory = new_manifest(bolt=True)
    command(pgo, "prepare-final-pair", "python3", "-B", helper, "pgo-prepare",
            directory + "/llvm-profiles.manifest", "D", f"{inside}/{pgo.name}/pgo-profiles",
            f"{directory}/D-clang.profdata.xz", "--bolt-profile", f"{directory}/D-clang.fdata.xz", "--llvm-version", "22.1.8")
    qualify(pgo, directory + "/llvm-profiles.manifest", "L3")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("g1", "g2-g3", "g4-g5", "g6-g7", "g4-manifest-only"))
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    if args.stage == "g1":
        build_ir(args.jobs)
    elif args.stage == "g2-g3":
        prepare_sysroots()
        capture_profile(prepared_rows())
    elif args.stage == "g4-g5":
        build_pgo(args.jobs)
    elif args.stage == "g4-manifest-only":
        print(new_manifest(), flush=True)
    else:
        capture_bolt(prepared_rows())
