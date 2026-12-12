"""Run the task 168 experiment with the three Base-Dev package builds."""
from collections import Counter
from datetime import datetime
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

EVIDENCE = Path(__file__).resolve().parent
REPORT = EVIDENCE.parents[3]
TASK = REPORT.parent
WORKSPACE = TASK.parents[1]
DATA = TASK / "local"
sys.path[:0] = [str(EVIDENCE.parent / name) for name in ("task168", "task167")]
sys.path.insert(0, str(REPORT / "tools/bolt/bench"))
import retest
import run_benchmark as prior
import bench

prior.bench = retest.BENCH = bench
bench.measure = retest.measure
NAMES = ("B0", "B1", "B3")
MULTI = tuple(range(1, 8))
SINGLE = (1,)
ZONE = ZoneInfo("America/Los_Angeles")
DEADLINE = datetime(2026, 12, 13, 22, tzinfo=ZONE)
FIXED = DATA / "fixed/root"
WORK = DATA / "work"
ORIGINAL = EVIDENCE.parent / "task168/manifest.json"
RUNTIME = ("glibc", "libgcc", "libstdc++", "libxml2", "liblzma", "libffi", "libzstd1", "zlib")


def read(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def record(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def extract(rpm, dest, *patterns):
    converter = subprocess.Popen(["rpm2cpio", rpm], stdout=subprocess.PIPE)
    with converter.stdout as stream:
        result = subprocess.run(["cpio", "-idm", "--quiet", "--no-absolute-filenames", *patterns],
                                cwd=dest, stdin=stream)
    if converter.wait() or result.returncode:
        raise RuntimeError(f"RPM extraction failed: {rpm}")


def indexed_rpms(receipt, directory):
    result = {}
    data = read(receipt)
    rows = data["published_packages"] if isinstance(data, dict) else data
    for row in rows:
        path = Path(row["path"]) if "path" in row else directory / row["filename"]
        if path.parent != directory:
            path = directory / path.name
        metadata = subprocess.check_output(["rpm", "-qp", "--qf", "%{NAME}\n%{VCS}\n", path], text=True).splitlines()
        if metadata[0] not in ("clang", "llvm", "libllvm"):
            continue
        actual = sha(path)
        if actual != row["sha256"]:
            raise RuntimeError(f"RPM checksum changed: {path}")
        result[metadata[0]] = {"path": str(path), "sha256": actual, "vcs": metadata[1]}
    if set(result) != {"clang", "llvm", "libllvm"}:
        raise RuntimeError(f"Incomplete RPM set in {receipt}")
    return result


def prepare():
    manifest = read(ORIGINAL)
    inputs = manifest["inputs"]
    single = manifest["single_inputs"]
    assert len(inputs) == 177 and len(single) == 30
    for row in inputs:
        path = Path(row["path"])
        if not path.resolve(strict=True).is_relative_to(WORKSPACE) or sha(path) != row["sha256"]:
            raise RuntimeError(f"Input file or identity changed: {path}")
    assert all({r["id"]: r["sha256"] for r in inputs}[r["id"]] == r["sha256"] for r in single)

    fixed_repo = WORKSPACE / "archive/task228/local/D/rpms"
    task228 = REPORT.parent.parent / "task228"
    task227 = REPORT.parent.parent / "task227"
    sources = {}
    for name, flavor in (("B0", "unoptimized"), ("B1", "only-bolt")):
        receipts = task228 / "report/tools/bolt/results/task228"
        sources[name] = indexed_rpms(receipts / f"{flavor}-rpm-sha256.json",
                                     task228 / "local" / flavor / "artifacts")
    sources["B3"] = indexed_rpms(task227 / "report/tools/bolt/results/task227/base-dev-1255391-rpms.json",
                                 task227 / "local/benchmark")

    FIXED.parent.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    runtime = {}
    for name in RUNTIME:
        rpms = [f for f in fixed_repo.glob(f"{name}-[0-9]*.x86_64.rpm")]
        if len(rpms) != 1:
            raise RuntimeError(f"Expected exactly one frozen runtime provider for {name}: {rpms}")
        rpm = rpms[0]
        runtime[name] = {"path": str(rpm), "sha256": sha(rpm)}

    variants = {}
    for name in NAMES:
        root = DATA / "compilers" / name
        root.mkdir(exist_ok=True, parents=True)
        for row in runtime.values():
            extract(Path(row["path"]), root, "./lib64/*", "./usr/lib64/*")
        extract(Path(sources[name]["clang"]["path"]), root, "./usr/bin/clang-22", "./usr/lib64/libclang-cpp.so*")
        extract(Path(sources[name]["libllvm"]["path"]), root, "./usr/lib64/libLLVM.so*")
        clang, loader = root / "usr/bin/clang-22", root / "lib64/ld-linux-x86-64.so.2"
        sections = subprocess.check_output(["readelf", "-SW", clang], text=True)
        bolt_sections = [line.strip() for line in sections.splitlines() if ".bolt" in line.lower()]
        v = {"root": str(root), "clang": str(clang), "loader": str(loader),
             "library_path": [str(root / folder) for folder in ("lib64", "usr/lib64")],
             "clang_sha256": sha(clang), "clang_bytes": clang.stat().st_size,
             "bolt_sections": bolt_sections, "loader_sha256": sha(loader), "rpms": sources[name]}
        assert bool(bolt_sections) == (name != "B0"), (name, bolt_sections)
        c = bench.use_variant(v, FIXED)
        loader_args = [c["loader"], "--inhibit-cache", "--library-path", ":".join(c["library_path"])]
        trace = subprocess.check_output([*loader_args, "--list", c["clang"]], text=True)
        for line in trace.splitlines():
            if " => " in line:
                resolved = Path(line.split(" => ", 1)[1].split()[0])
                if resolved != Path(c["loader"]) and not resolved.resolve(strict=True).is_relative_to(root):
                    raise RuntimeError(f"Runtime dependency escapes the fixed root: {line}")
        v["runtime_resolution"] = trace
        v["version"] = subprocess.check_output([*loader_args, c["clang"], "--no-default-config", "--version"], text=True)
        assert "clang version 22.1.8" in v["version"]
        variants[name] = v
    record(EVIDENCE / "manifest.json", {"source_revision": "67192b4ef0f409fe1853cb4f503f40ac4acebda0",
                                          "variants": variants, "runtime_rpms": runtime,
                                          "captured_at": datetime.now(ZONE).isoformat(),
                                          "multi_cpus": MULTI, "single_cpus": SINGLE,
                                          "inputs": inputs, "single_inputs": single})


def sample_cpus():
    counters = {}
    for line in Path("/proc/stat").read_text().splitlines():
        name, *fields = line.split()
        if name not in {f"cpu{cpu}" for cpu in MULTI}:
            continue
        user, nice, sys_cpu, idle, iowait, irq, softirq, stolen, *_ = map(int, fields)
        counters[name] = (user + nice + sys_cpu + irq + softirq + stolen,
                          user + nice + sys_cpu + idle + iowait + irq + softirq + stolen)
    return counters


def idle_window():
    first = sample_cpus()
    time.sleep(2)
    last = sample_cpus()
    return {cpu: (last[cpu][0] - busy) / (last[cpu][1] - total) for cpu, (busy, total) in first.items()}


def batch(name, rows, cpus, dest, variants):
    c = bench.use_variant(variants[name], FIXED)
    return retest.batch_with_environment(c, rows, cpus, WORK, dest)


def compare(left, right, rows):
    a = {r["tu"]: r.get("object") for r in left["measurements"]}
    b = {r["tu"]: r.get("object") for r in right["measurements"]}
    out = []
    for row in rows:
        key = row["id"]
        c = {"tu": key, **bench.compare_objects(a[key], b[key])}
        out.append(c)
        if c["status"] != "IDENTICAL":
            c.update(left_object=a[key], right_object=b[key])
            break
    return out


def clean_objects(directory):
    for name in ("objects", "retry-objects"):
        for path in directory.glob(f"*/{name}"):
            shutil.rmtree(path)


def calibration(manifest, sequence):
    start = retest.environment(MULTI)
    idle_before = idle_window()
    # Task 168 preserved round dispersion but specified no numeric admission
    # threshold. Repeat the same B0 workload within each calibration round.
    root = DATA / "calibration" / f"{sequence:03d}"
    vals = {}
    for mode, cpus in (("multi", MULTI), ("single", SINGLE)):
        rows = manifest["single_inputs"]
        batches = [batch("B0", rows, cpus, root / mode / label, manifest["variants"])
                   for label in ("first", "second")]
        checks = compare(*batches, rows)
        if any(c["status"] != "IDENTICAL" for c in checks):
            record(EVIDENCE / "failure.json", {"where": str(root / mode), "comparisons": checks})
            raise RuntimeError("Calibration objects disagree or a compile failed")
        vals[mode] = {}
        for measure in ("tu_cpu_seconds_sum", "elapsed_seconds"):
            t = [r[measure] for r in batches]
            vals[mode][measure] = {"runs": t, "spread": abs(t[0] - t[1]) / (sum(t) / 2)}
        clean_objects(root / mode)
    idle_after = idle_window()
    end = retest.environment(MULTI)
    reasons = []
    if set(start["governors"].values()) != {"performance"} or set(end["governors"].values()) != {"performance"}:
        reasons.append("performance governor absent on selected P cores")
    if max(*idle_before.values(), *idle_after.values()) > 0.10:
        reasons.append("selected P core exceeded 10 percent busy outside calibration")
    for mode, stats in vals.items():
        if stats["tu_cpu_seconds_sum"]["spread"] > 0.03 or stats["elapsed_seconds"]["spread"] > 0.05:
            reasons.append(f"{mode} same-round relative spread exceeds 3 percent CPU or 5 percent wall")
    entry = {"sequence": sequence, "at": start["at"], "environment_start": start,
             "environment_end": end, "selected_cpu_busy_before": idle_before, "selected_cpu_busy_after": idle_after,
             "measurements": vals, "controlled": not reasons, "reasons": reasons}
    record(EVIDENCE / "calibration" / f"attempt-{sequence:03d}.json", entry)
    print(json.dumps({"calibration": sequence, "controlled": not reasons, "reasons": reasons}), flush=True)
    return entry


def formal_mode(mode, rows, cpus, count, variants):
    for index in range(count + 1):
        phase = f"round-{index:02d}" if index else "warmup"
        disk = shutil.disk_usage(WORK).free
        if disk < 40 * (1 << 30):
            raise RuntimeError(f"Benchmark disk watchdog: {disk} bytes available")
        root = DATA / "formal" / mode / phase
        output = EVIDENCE / mode / (phase + ".json")
        order = bench.rotation(NAMES, max(index - 1, 0))
        row = {"round": index, "order": order, "environment_start": retest.environment(MULTI),
               "variants": {}, "comparisons": []}
        for name in order:
            data = batch(name, rows, cpus, root / name, variants)
            row["variants"][name] = data
            if not data["all_passed"] or {r["cpu"] for r in data["measurements"]} != set(cpus):
                record(output, row)
                raise RuntimeError(f"Compile/affinity failure: {mode} {phase} {name}")
            for other in row["variants"]:
                if other == name:
                    continue
                for check in compare(data, row["variants"][other], rows):
                    row["comparisons"].append({"left": name, "right": other, **check})
                    if check["status"] != "IDENTICAL":
                        record(output, row)
                        record(EVIDENCE / "failure.json", {"mode": mode, "phase": phase,
                                                            "left": name, "right": other, **check})
                        raise RuntimeError(f"Object bytes differ: {mode} {phase} {name}/{other} {check['tu']}")
        if index:
            for name in order:
                initial = row["variants"][name]
                if not any(item["anomalous"] for item in initial["measurements"]):
                    continue
                c = bench.use_variant(variants[name], FIXED)
                repeated = bench.repeat_batch(initial, c, rows, [cpus[0]], WORK, root / name, 0)
                initial.update(anomaly_retries=repeated["anomaly_retries"],
                               retry_elapsed_seconds=repeated["retry_elapsed_seconds"])
                for retry in initial["anomaly_retries"]:
                    if retry["objects"]["status"] != "IDENTICAL":
                        record(output, row)
                        record(EVIDENCE / "failure.json", {"mode": mode, "phase": phase,
                                                            "variant": name, "retry": retry})
                        raise RuntimeError(f"Retry object bytes differ: {mode} {phase} {name}")
        row["environment_end"] = retest.environment(MULTI)
        row["group"] = ("interference" if row["environment_start"]["build_process_names"] or
                        row["environment_end"]["build_process_names"] else "quiet")
        record(output, row)
        clean_objects(root)
        print(f"{mode} {phase}: {dict(Counter(x['status'] for x in row['comparisons']))}", flush=True)
    record(EVIDENCE / mode / "complete.json", {"formal_rounds": count})


def run():
    manifest = read(EVIDENCE / "manifest.json")
    assert set(MULTI) <= os.sched_getaffinity(0)
    for sequence in range(len(list((EVIDENCE / "calibration").glob("attempt-*.json"))) + 1, 999):
        started = time.monotonic()
        result = calibration(manifest, sequence)
        now = datetime.now(ZONE)
        if result["controlled"] or now >= DEADLINE:
            break
        time.sleep(min(max(0, 900 - (time.monotonic() - started)), (DEADLINE - now).total_seconds()))
    record(EVIDENCE / "admission.json", {**result, "deadline": DEADLINE.isoformat(),
                                         "disposition": "controlled" if result["controlled"] else "uncontrolled_deadline"})
    formal_mode("multi", manifest["inputs"], MULTI, 10, manifest["variants"])
    formal_mode("single", manifest["single_inputs"], SINGLE, 5, manifest["variants"])
    record(EVIDENCE / "complete.json", {"ended": datetime.now(ZONE).isoformat(), "controlled": result["controlled"]})


if __name__ == "__main__":
    {"prepare": prepare, "run": run}[sys.argv[1]]()
