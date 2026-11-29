#!/usr/bin/env python3
"""Measure held-out compiler inputs with the same paths and cores across variants."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import filecmp
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import time

BUILD_TOOLS = {"gbs", "gbs-build", "rpmbuild", "ninja", "make", "llvm-bolt", "ld.lld"}

def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def rotation(keys, round_index):
    offset = round_index % len(keys)
    return keys[offset:] + keys[:offset]

def quartiles(values):
    ordered = sorted(values)
    if not ordered:
        return None
    q1, _, q3 = statistics.quantiles(ordered, n=4, method="inclusive") if len(ordered) > 1 else [ordered[0]]*3
    return {"count": len(ordered), "min": ordered[0], "q1": q1, "median": statistics.median(ordered),
            "q3": q3, "max": ordered[-1], "iqr": q3-q1}

def argv_for(variant, input_row, output):
    return [variant["loader"], "--inhibit-cache", "--library-path", ":".join(variant["library_path"]),
            variant["clang"], "--no-default-config", "-fintegrated-cc1",
            *input_row["flags"], "-x", {"c":"cpp-output", "c++":"c++-cpp-output"}[input_row["language"]],
            "-c", input_row["path"], "-o", str(output)]

def variant_at(variant, alias):
    root = Path(variant["root"])
    if not root.is_absolute() or not root.is_dir():
        raise ValueError(f"Invalid private root {root}")

    def rebase(value):
        original = Path(value)
        original.resolve(strict=True).relative_to(root.resolve())
        return str(alias / original.relative_to(root))

    return {**variant, "loader": rebase(variant["loader"]), "clang": rebase(variant["clang"]),
            "library_path": [rebase(value) for value in variant["library_path"]]}

def use_variant(variant, alias):
    compiler = variant_at(variant, alias)
    temporary = alias.with_suffix(".next")
    temporary.symlink_to(variant["root"], target_is_directory=True)
    temporary.replace(alias)
    # The kernel resolves symlink targets for /proc/self/exe. The compiler
    # records that executable path, so the loader itself needs a stable file.
    loader = alias.parent / "loader"
    temporary = loader.with_suffix(".next")
    shutil.copy2(variant["loader"], temporary)
    temporary.replace(loader)
    compiler["loader"] = str(loader)
    return compiler

def compare_objects(a, b, objcopy=None):
    if not (a and b):
        return {"status": "UNVERIFIED"}
    if filecmp.cmp(a["path"], b["path"], shallow=False):
        return {"status": "IDENTICAL"}
    result = {"status": "DIFFERENT"}
    if objcopy is None:
        return result
    with tempfile.TemporaryDirectory(dir=Path(a["path"]).parent) as directory:
        dest = [Path(directory) / name for name in ("baseline.o", "candidate.o")]
        for original, target in zip((a, b), dest):
            try:
                p = subprocess.run([objcopy, "--remove-section=.GCC.command.line", original["path"], target],
                                   capture_output=True, text=True, timeout=60)
            except (OSError, subprocess.TimeoutExpired) as error:
                result["without_command_line"] = "UNVERIFIED"
                result["objcopy_error"] = str(error)
                return result
            if p.returncode:
                result["without_command_line"] = "UNVERIFIED"
                result["objcopy_error"] = p.stderr
                return result
        result["without_command_line"] = "IDENTICAL" if filecmp.cmp(*dest, shallow=False) else "DIFFERENT"
    return result


def cores(text, allowed):
    selected = []
    for entry in text.split(","):
        if not re.fullmatch(r"[0-9]+(?:-[0-9]+)?", entry):
            raise ValueError(f"Invalid CPU entry {entry!r}")
        ends = [int(x) for x in entry.split("-")]
        if ends[0] > ends[-1] or ends[-1] > max(allowed):
            raise ValueError(f"Invalid CPU range {entry}")
        selected.extend(range(ends[0], ends[-1] + 1))
    if len(selected) != len(set(selected)) or not set(selected) <= allowed:
        raise ValueError("Select distinct CPUs from the process affinity mask")
    return selected


def read_sysfs(path):
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return None


def cpu_identity(cpu):
    node = Path(f"/sys/devices/system/cpu/cpu{cpu}")
    return tuple(read_sysfs(node/"topology"/field) for field in ("physical_package_id", "core_id"))


def validate_cores(cpus):
    identities = [cpu_identity(n) for n in cpus]
    if any(None in row for row in identities) or len(set(identities)) != len(identities):
        raise ValueError("Select one CPU per physical core with readable topology")
    performance = read_sysfs(Path("/sys/devices/cpu_core/cpus"))
    if performance is not None:
        cpu_max = os.cpu_count() or (max(cpus) + 1)
        if not set(cpus) <= set(cores(performance, set(range(cpu_max)))):
            raise ValueError("The selected set includes an energy-efficient core")


def environment(cpus):
    counts = Counter()
    for p in Path("/proc").iterdir():
        if p.name.isdecimal() and (name:=read_sysfs(p/"comm")) in BUILD_TOOLS:
            counts[name] += 1
    roots = [Path(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq") for cpu in cpus]
    sensors = {}
    for channel in Path("/sys/class/hwmon").glob("hwmon*/temp*_input"):
        value = read_sysfs(channel)
        if value is not None and value.lstrip("-").isdigit():
            sensors[str(channel)] = int(value)
    return {"time_unix": time.time(), "loadavg": list(os.getloadavg()),
            "build_process_names": dict(counts), "temperature_millicelsius": sensors,
            "cpus": {str(n): {"governor": read_sysfs(p/"scaling_governor"),
                              "current_khz": read_sysfs(p/"scaling_cur_freq")}
                     for n, p in zip(cpus, roots)}}


def validate_inputs(inputs, training):
    hashes = {row["sha256"] for row in training}
    uuids = {row["id"] for row in training}
    sources = {(row["package"], row["source"]) for row in training}
    if not hashes:
        raise ValueError("Supply a nonempty training identity register")
    seen_ids, seen_sources = set(), set()
    for row in inputs:
        key, digest_value = row["id"], row["sha256"]
        identity = (row["package"], row["source"])
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", key) or key in seen_ids:
            raise ValueError(f"Unsafe or duplicate translation unit ID {key!r}")
        if identity in seen_sources:
            raise ValueError(f"Duplicate held-out source: {identity}")
        if key in uuids or digest_value in hashes or identity in sources:
            raise ValueError(f"Training overlap: {key}")
        seen_ids.add(key)
        seen_sources.add(identity)
        path = Path(row["path"])
        if not path.is_absolute() or path.stat().st_size != row["bytes"] or digest(path) != digest_value:
            raise ValueError(f"Translation unit identity differs: {key}")
        if row["language"] not in {"c", "c++"} or "-O2" not in row["flags"]:
            raise ValueError(f"Check language and -O2 for {key}")
        if row["size_band"] not in {"small", "medium", "large"}:
            raise ValueError(f"Unexpected size band for {key}")
    if not seen_ids:
        raise ValueError("Supply a nonempty held-out input set")


def measure(variant, tu, cpu, work, logs, objects, tools, timeout, suffix=""):
    stem = tu["id"]
    obj = work/(stem+".o")
    done = objects/(stem+suffix+".o")
    out_path = logs/(stem+suffix+".stdout")
    err_path = logs/(stem+suffix+".stderr")
    obj.unlink(missing_ok=True)
    cmd = [tools["timeout"], "--kill-after=5s", f"{timeout}s",
           tools["taskset"], "--cpu-list", str(cpu), *argv_for(variant, tu, obj)]
    start = time.perf_counter_ns()
    with out_path.open("xb") as out, err_path.open("xb") as err:
        p = subprocess.Popen(cmd, cwd=work, stdout=out, stderr=err,
                             env={**os.environ, "LC_ALL":"C", "LD_LIBRARY_PATH":"", "LD_PRELOAD":""})
        _, status, usage = os.wait4(p.pid, 0)
        p.returncode = os.waitstatus_to_exitcode(status)
    wall = (time.perf_counter_ns()-start)/1e9
    cpu_usec = round((usage.ru_utime+usage.ru_stime)*1e6)
    passed = p.returncode == 0 and obj.is_file() and obj.stat().st_size > 0 and cpu_usec > 0
    row = {"tu":stem, "cpu":cpu, "cpu_usec":cpu_usec, "wall_seconds":wall,
           "user_usec":round(usage.ru_utime*1e6), "sys_usec":round(usage.ru_stime*1e6),
           "max_rss_bytes":usage.ru_maxrss*1024, "status":"PASS" if passed else "FAIL",
           "rc":p.returncode, "argv":cmd, "stdout":str(out_path), "stderr":str(err_path)}
    row["anomalous"] = passed and wall > 1.5*cpu_usec/1e6 and wall-cpu_usec/1e6 > 1
    if passed:
        obj.rename(done)
        row["object"] = {"path":str(done),"bytes":done.stat().st_size,"sha256":digest(done)}
    return row


def run_batch(variant, inputs, cpus, work, folder, tools, timeout):
    logs, objects = folder/"logs", folder/"objects"
    logs.mkdir(parents=True)
    objects.mkdir()
    def worker(cpu, shard):
        return [measure(variant, tu, cpu, work, logs, objects, tools, timeout) for tu in shard]
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=len(cpus)) as pool:
        futures = [pool.submit(worker, cpu, inputs[i::len(cpus)]) for i, cpu in enumerate(cpus)]
        done = {row["tu"]:row for job in futures for row in job.result()}
    return {"measurements":[done[tu["id"]] for tu in inputs],
            "wall_seconds":time.perf_counter()-start, "repeats":[]}


def repeat_anomalous(variant, inputs, batch, work, folder, tools, timeout):
    for tu, row in zip(inputs, batch["measurements"]):
        if row["anomalous"]:
            repeated = measure(variant, tu, row["cpu"], work, folder/"logs", folder/"objects",
                               tools, timeout, suffix=".repeat")
            row_check = compare_objects(row.get("object"), repeated.get("object"), tools.get("objcopy"))
            batch["repeats"].append({"measurement":repeated,"objects":row_check})


def run(config, output, cpus, rounds, timeout):
    inputs = config["inputs"]
    variants = config["variants"]
    tools = config["tools"]
    baseline = config.get("baseline", "V0")
    if len(variants) < 2 or baseline not in variants:
        raise ValueError("Provide the reference variant and at least one candidate")
    if not {"timeout", "taskset"} <= tools.keys():
        raise ValueError("Provide timeout and taskset executables")
    validate_inputs(inputs, config["training"])
    alias = output/"current-root"
    layouts = []
    for name, variant in variants.items():
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
            raise ValueError(f"Unsafe variant name {name!r}")
        layouts.append(variant_at(variant, alias))
        for field, key in (("clang","sha256"),("loader","loader_sha256")):
            if digest(Path(variant[field])) != variant[key]:
                raise ValueError(f"Variant identity differs: {variant[field]}")
    if any(any(k[field]!=layouts[0][field] for field in ("clang","loader","library_path"))
           for k in layouts[1:]):
        raise ValueError("Compiler, loader, and library layouts must match")
    for name,value in tools.items():
        if not Path(value).is_absolute() or not os.access(value,os.X_OK):
            raise ValueError(f"Tool must be an executable absolute path: {name}")
    output.mkdir(parents=False,exist_ok=False)
    work = output/"work"
    work.mkdir()
    write_json(output/"manifest.json", {**config,"cpus":cpus,"rounds":rounds})
    valid = True
    labels = list(variants)
    for index in range(rounds+1):
        phase = "warmup" if index==0 else f"round-{index:02d}"
        order = rotation(labels,max(index-1,0))
        row = {"round":index,"order":order,"environment_start":environment(cpus),"variants":{}}
        for name in order:
            compiler = use_variant(variants[name],alias)
            row["variants"][name] = run_batch(compiler,inputs,cpus,work,
                                               output/phase/name,tools,timeout)
        if index:
            for name in order:
                batch = row["variants"][name]
                if any(item["anomalous"] for item in batch["measurements"]):
                    compiler = use_variant(variants[name],alias)
                    repeat_anomalous(compiler,inputs,batch,work,output/phase/name,tools,timeout)
        row["comparisons"] = []
        ref = row["variants"][baseline]["measurements"]
        for name, batch in row["variants"].items():
            valid &= all(item["status"]=="PASS" for item in batch["measurements"])
            for rep in batch["repeats"]:
                valid &= rep["objects"]["status"]=="IDENTICAL"
            if name==baseline:
                continue
            for a, b in zip(ref, batch["measurements"]):
                status = compare_objects(a.get("object"),b.get("object"),tools.get("objcopy"))
                row["comparisons"].append({"variant":name,"tu":a["tu"],**status})
                valid &= status["status"]=="IDENTICAL"
        row["environment_end"] = environment(cpus)
        write_json(output/(phase+".json"), row)
    write_json(output/"qualification.json",{"object_identity_and_compiles_passed":bool(valid)})
    return valid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--cpus",required=True,help="CPU IDs or ranges, one per physical core")
    parser.add_argument("--rounds",type=int,default=5)
    parser.add_argument("--timeout",type=float,default=600,help="Seconds per compile")
    args=parser.parse_args()
    if args.rounds<1 or args.timeout<=0:
        parser.error("Rounds and timeout must be positive")
    try:
        cpus=cores(args.cpus,os.sched_getaffinity(0))
        validate_cores(cpus)
        return 0 if run(json.loads(args.config.read_text()),args.output.resolve(),cpus,args.rounds,args.timeout) else 1
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2,f"{error}\n")


if __name__=="__main__":
    raise SystemExit(main())
