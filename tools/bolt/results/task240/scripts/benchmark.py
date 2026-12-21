"""Resume paired 168-style CPU benchmarks with per-batch environment receipts."""
import argparse
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import random
import re
import statistics
import subprocess as sp
import time
from zoneinfo import ZoneInfo

from prepare import receipt, sha, work, workspace, evidence

old = workspace / "archive/task237/local"
tizen = workspace / "archive/task229/report/tools/bolt/results/task229/manifest.json"
common = workspace / "archive/task229/local/compilers/B3"
loader = common / "lib64/ld-linux-x86-64.so.2"
runtime = ":".join(str(common / path) for path in ("lib64", "usr/lib64"))
compilers = {"G": old / "bin-G/clang",
             "T3": workspace / "archive/task233/local/base/tizen-base-dev_20261214.053025/elf/x86_64-clang",
             **{name: work / "compilers" / name / "clang" for name in ("L0", "L3")}}
fixed = {"G": "b8af43dd56616b3eddc5c218833cabf4281c3ebfca63c8cb3a31ad694436dca5",
         "T3": "be80264cbefde5ec14e6c765683e8a245c0ab4e5a64d241529976b251fe83857"}
env = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "LD_PRELOAD")}
env["LC_ALL"] = "C"
scratch = work / "benchmark-tmp"


def sample(cpus):
    values = {}
    roots = sorted(Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq"))
    for base in roots:
        cpu = int(base.parent.name[3:])
        values[cpu] = {field: (base / field).read_text().strip() if (base / field).exists() else None
                       for field in ("scaling_governor", "scaling_cur_freq")}
    return {"cpus": values, "pinned": list(cpus), "loadavg": os.getloadavg()}


def verified(name, path):
    expected = fixed.get(name)
    if expected is None:
        expected = json.loads((evidence / f"{name}-compiler.json").read_text())["sha256"]
    if sha(path) != expected:
        raise ValueError(f"{name} compiler checksum changed")
    return expected


def flags(items):
    mapping = {
        "--warning-suppression-mappings=../build/config/warning_suppression.txt":
            f"--warning-suppression-mappings={old}/chromium/build/config/warning_suppression.txt",
        "--sysroot=../../../../../../": f"--sysroot={old}/sysroot",
    }
    return [mapping.get(flag, flag) for flag in items]


def compile_one(tu, cpu, compiler, trace=None, hash_output=False):
    path = Path(tu["path"])
    obj = scratch / f"{cpu}.o"
    obj.unlink(missing_ok=True)
    err = scratch / f"{cpu}.err"
    language = "c++-cpp-output" if tu["language"] == "c++" else "cpp-output"
    argv = ["taskset", "-c", str(cpu), str(loader), "--inhibit-cache", "--library-path", runtime,
            str(compilers[compiler]), "--no-default-config", *flags(tu["flags"]), "-x",
            language, "-c", str(path), "-o", str(obj)]
    if trace:
        argv.append(f"-ftime-trace={trace}")
    before = time.monotonic()
    with err.open("wb") as stream:
        pid = os.posix_spawnp(argv[0], argv, env, file_actions=[(os.POSIX_SPAWN_DUP2, stream.fileno(), 2)])
        _, status, usage = os.wait4(pid, 0)
    if status != 0 or not obj.is_file():
        raise RuntimeError(f"{compiler} {tu['id']} {os.waitstatus_to_exitcode(status)}: {err.read_text()[-4000:]}")
    wall = time.monotonic() - before
    digest = sha(obj) if hash_output else None
    obj.unlink()
    err.unlink()
    return dict(tu=tu["id"], cpu=cpu, cpu_s=usage.ru_utime + usage.ru_stime,
                user_s=usage.ru_utime, sys_s=usage.ru_stime, rss_kib=usage.ru_maxrss,
                wall_s=wall, **({"object_sha256": digest} if hash_output else {}))


def summarize(results, variants, rows, rounds):
    summaries = {}
    for v in variants:
        totals = [sum(row["cpu_s"] for row in results[i, v]["rows"]) for i in range(rounds)]
        walls = [results[i, v]["wall_s"] for i in range(rounds)]
        iqr = lambda data: statistics.quantiles(data, n=4, method="inclusive")[2] - statistics.quantiles(data, n=4, method="inclusive")[0]
        summaries[v] = dict(cpu_median_s=statistics.median(totals), cpu_iqr_s=iqr(totals),
            wall_median_s=statistics.median(walls), wall_iqr_s=iqr(walls),
            max_rss_kib=max(row["rss_kib"] for i in range(rounds) for row in results[i, v]["rows"]))
    pairs = {}
    for index, reference in enumerate(variants):
        for variant in variants[index + 1:]:
            per_tu = {tu["id"]: [] for tu in rows}
            for i in range(rounds):
                ref = {row["tu"]: row["cpu_s"] for row in results[i, reference]["rows"]}
                for row in results[i, variant]["rows"]:
                    per_tu[row["tu"]].append(row["cpu_s"] / ref[row["tu"]])
            medians = {key: statistics.median(values) for key, values in per_tu.items()}
            logs = [math.log(value) for value in medians.values()]
            randomizer = random.Random(f"240-{variant}-{reference}")
            draws = sorted(math.exp(statistics.mean(randomizer.choices(logs, k=len(rows)))) for _ in range(10_000))
            pairs[f"{variant}/{reference}"] = dict(geomean=math.exp(statistics.mean(logs)),
                ci95=[draws[249], draws[9749]], per_tu_median=medians)
    return summaries, pairs


ZONE = ZoneInfo("America/Los_Angeles")


def glibc_ticks():
    marker = re.compile(r"(?i)(?:^|[^a-z0-9])glibc(?:[^a-z0-9]|$)")
    tasks = {}
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            group = (proc / "cgroup").read_text()
            if "llvm-opt-task240-" in group:
                continue
            argv = (proc / "cmdline").read_bytes()
            if not argv:
                continue
            cwd = os.readlink(proc / "cwd")
            if not marker.search(group + " " + cwd + " " + os.fsdecode(argv).replace("\0", " ")):
                continue
            for task in (proc / "task").iterdir():
                try:
                    stat = (task / "stat").read_text()
                    end = stat.rindex(")")
                    args = stat[end + 2:].split()
                    tasks[(int(task.name), int(args[19]))] = {
                        "pid": int(proc.name), "tid": int(task.name),
                        "comm": stat[stat.index("(") + 1:end], "cpu": int(args[36]),
                        "ticks": int(args[11]) + int(args[12]), "state": args[0],
                    }
                except OSError:
                    continue
        except OSError:
            continue
    return tasks


def glibc_on_cores(first, last, cpus):
    running = []
    for key, task in last.items():
        prior = first.get(key)
        delta = task["ticks"] - prior["ticks"] if prior else task["ticks"]
        selected = {task["cpu"], prior["cpu"] if prior else task["cpu"]} & set(cpus)
        if selected and (delta > 0 or task["state"] == "R" and task["cpu"] in selected):
            running.append({**task, "delta_ticks": delta, "selected_cpus": sorted(selected)})
    return running


def idle_window(cpus):
    names = {f"cpu{cpu}": cpu for cpu in cpus}

    def counters():
        data = {}
        for line in Path("/proc/stat").read_text().splitlines():
            name, *fields = line.split()
            if name in names:
                user, nice, system, idle, iowait, irq, softirq, stolen = map(int, fields[:8])
                busy = user + nice + system + irq + softirq + stolen
                data[names[name]] = busy, busy + idle + iowait
        if data.keys() != set(cpus):
            raise RuntimeError("Cannot read idle counters for each selected P core")
        return data

    first = counters()
    glibc = glibc_ticks()
    time.sleep(2)
    last = counters()
    busy = {cpu: (last[cpu][0] - total_busy) / (last[cpu][1] - total)
            for cpu, (total_busy, total) in first.items()}
    return busy, glibc_on_cores(glibc, glibc_ticks(), cpus)


def phase_environment(cpus):
    snapshot = sample(cpus)
    temperatures = {}
    for zone in Path("/sys/class/thermal").glob("thermal_zone*"):
        try:
            temperatures[(zone / "type").read_text().strip()] = int((zone / "temp").read_text()) / 1000
        except (OSError, ValueError):
            continue
    snapshot["temperature_c"] = temperatures
    snapshot["at"] = datetime.now(ZONE).isoformat()
    return snapshot


def quiet(cpus, before, after, busy_before, busy_after):
    governors = [env["cpus"].get(cpu, {}).get("scaling_governor")
                 for env in (before, after) for cpu in cpus]
    return (all(value == "performance" for value in governors)
            and max(*busy_before.values(), *busy_after.values()) <= 0.10)


def noise_wait(begin):
    now = datetime.now(ZONE)
    retry = now + timedelta(minutes=15)
    print(f"Benchmark admission waiting until {retry.isoformat()}", flush=True)
    time.sleep(max(0, (retry - now).total_seconds()))


def measure_batch(rows, cpus, variant, *, hash_output=False):
    def lane(items, cpu):
        return [compile_one(tu, cpu, variant, hash_output=hash_output) for tu in items]

    start = time.monotonic()
    with ThreadPoolExecutor(len(cpus)) as pool:
        runs = [pool.submit(lane, rows[idx::len(cpus)], cpu) for idx, cpu in enumerate(cpus)]
        measured = [item for future in runs for item in future.result()]
    return measured, time.monotonic() - start


def admit_benchmark(cpus, prefix):
    directory = evidence / prefix / "calibration"
    directory.mkdir(parents=True, exist_ok=True)
    calibration = json.loads(tizen.read_text())["single_inputs"]
    if len(calibration) != 30 or any(sha(Path(row["path"])) != row["sha256"] for row in calibration):
        raise ValueError("The task 229 calibration corpus identity differs")
    verified("L0", compilers["L0"])
    while True:
        begin = time.monotonic()
        before = phase_environment(cpus)
        idle_before, glibc_before = idle_window(cpus)
        batch = []
        idle_after = idle_before
        glibc_after = []
        cpu_spread = wall_spread = None
        reasons = []
        if glibc_before:
            reasons.append("glibc probe active on selected P cores")
        elif max(idle_before.values()) > 0.10:
            reasons.append("idle-window maximum CPU utilization exceeds 10 percent")
        elif not quiet(cpus, before, before, idle_before, idle_before):
            reasons.append("performance governor absent on a selected core")
        else:
            batch = [measure_batch(calibration, cpus, "L0", hash_output=True) for _ in range(2)]
            fingerprints = [{row["tu"]: row["object_sha256"] for row in measurements}
                            for measurements, _ in batch]
            if fingerprints[0] != fingerprints[1]:
                raise RuntimeError("Repeated L0 calibration produced different object files")
            cpu = [sum(row["cpu_s"] for row in measurements) for measurements, _ in batch]
            wall = [elapsed for _, elapsed in batch]
            cpu_spread = abs(cpu[0] - cpu[1]) / statistics.mean(cpu)
            wall_spread = abs(wall[0] - wall[1]) / statistics.mean(wall)
            idle_after, glibc_after = idle_window(cpus)
            if cpu_spread > 0.03 or wall_spread > 0.05:
                reasons.append("same-round relative spread exceeds 3 percent CPU or 5 percent wall")
        after = phase_environment(cpus)
        if glibc_after:
            reasons.append("glibc probe active on selected P cores after calibration")
        if batch and not quiet(cpus, before, after, idle_before, idle_after):
            reasons.append("a selected core changed governor or exceeded 10 percent busy")
        name = f"attempt-{time.time_ns()}.json"
        record = dict(controlled=not reasons, reasons=reasons, cpus=cpus,
                      environment_start=before, environment_end=after, selected_cpu_busy_before=idle_before,
                      selected_cpu_busy_after=idle_after, cpu_spread=cpu_spread, wall_spread=wall_spread,
                      glibc_before=glibc_before, glibc_after=glibc_after,
                      measurements=batch, reference="L0, the same 30 TUs and the suite's selected cores")
        receipt(f"{prefix}/calibration/{name}", record)
        print(f"Calibration {prefix} {name}: {record['controlled']}, {reasons}", flush=True)
        if record["controlled"]:
            return f"calibration/{name}"
        noise_wait(begin)


def record_round(prefix, rnd, decision, batches):
    for variant, batch in batches.items():
        receipt(f"{prefix}/{rnd}-{variant}.json", batch)
    receipt(f"{prefix}/round-{rnd}-admission.json", decision)


def collect_round(rows, cpus, rnd, order, hashes):
    batches = {}
    for variant in order:
        start = sample(cpus)
        measured, wall = measure_batch(rows, cpus, variant)
        batches[variant] = dict(round=rnd, variant=variant, affinity=list(cpus), identities=hashes,
             start=start, end=sample(cpus), wall_s=wall, rows=measured)
    return batches


def run_controlled_round(rows, cpus, rnd, order, variants, hashes, prefix, calibration):
    directory = evidence / prefix
    ready = directory / f"round-{rnd}-admission.json"
    # A resumed run can reuse a round only after the whole round was accepted.
    if ready.is_file():
        return [json.loads((directory / f"{rnd}-{v}.json").read_text()) for v in variants], calibration
    while True:
        if calibration is None:
            calibration = admit_benchmark(cpus, prefix)
        begin = time.monotonic()
        before = phase_environment(cpus)
        idle_before, glibc_before = idle_window(cpus)
        batches = {}
        glibc_run = []
        if not glibc_before and quiet(cpus, before, before, idle_before, idle_before):
            first = glibc_ticks()
            batches = collect_round(rows, cpus, rnd, order, hashes)
            glibc_run = glibc_on_cores(first, glibc_ticks(), cpus)
        idle_after, glibc_after = idle_window(cpus)
        after = phase_environment(cpus)
        clean = (bool(batches) and not (glibc_before or glibc_run or glibc_after)
                 and quiet(cpus, before, after, idle_before, idle_after)
                 and all(quiet(cpus, batch["start"], batch["end"], idle_before, idle_after)
                         for batch in batches.values()))
        decision = dict(controlled=clean, calibration=calibration, order=order,
                        selected_cpu_busy_before=idle_before, selected_cpu_busy_after=idle_after,
                        environment_start=before, environment_end=after,
                        glibc_before=glibc_before, glibc_during=glibc_run, glibc_after=glibc_after)
        if clean:
            record_round(prefix, rnd, decision, batches)
            return [batches[v] for v in variants], calibration
        if glibc_before or glibc_run or glibc_after:
            print(f"glibc probe occupied a selected P core during {prefix} round {rnd}", flush=True)
        receipt(f"{prefix}/calibration/rejected-round-{rnd}-{time.time_ns()}.json",
                {**decision, "batches": batches})
        noise_wait(begin)
        calibration = None


def run_bench(suite, cpus, rounds, variants):
    rows = json.loads((old / "chromium-inputs.json").read_text()) if suite == "chromium" else (
           json.loads(tizen.read_text())["single_inputs" if suite == "tizen30" else "inputs"])
    assert len(rows) == {"chromium": 40, "tizen30": 30, "tizen177": 177}[suite]
    hashes = {name: verified(name, compilers[name]) for name in variants}
    for tu in rows:
        if sha(Path(tu["path"])) != tu["sha256"]:
            raise ValueError(f"Changed benchmark TU: {tu['id']}")
    scratch.mkdir(exist_ok=True)
    prefix = f"{suite}-{len(cpus)}core-{'-'.join(variants)}"
    directory = evidence / prefix
    directory.mkdir(exist_ok=True)

    def lane(items, cpu, variant):
        return [compile_one(tu, cpu, variant) for tu in items]

    results = {}
    changed = []
    calibration = None
    for rnd in range(-1, rounds):
        order = variants[rnd % len(variants):] + variants[:rnd % len(variants)]
        if "L3" in variants:
            batches, calibration = run_controlled_round(rows, cpus, rnd, order, variants, hashes, prefix, calibration)
            for value in batches:
                variant = value["variant"]
                if value["identities"] != hashes or value["affinity"] != list(cpus):
                    raise ValueError(f"Controlled checkpoint identity mismatch: round {rnd}, {variant}")
                results[rnd, variant] = value
                if any(row["scaling_governor"] != "performance"
                       for label in ("start", "end") for row in value[label]["cpus"].values()):
                    changed.append({"round": rnd, "variant": variant})
                print(prefix, rnd, variant, round(value["wall_s"], 3), flush=True)
            continue
        for v in order:
            path = directory / f"{rnd}-{v}.json"
            if path.is_file():
                value = json.loads(path.read_text())
                if value["identities"] != hashes or value["affinity"] != list(cpus):
                    raise ValueError(f"Checkpoint identity mismatch: {path}")
            else:
                before = sample(cpus)
                start = time.monotonic()
                with ThreadPoolExecutor(len(cpus)) as pool:
                    runs = [pool.submit(lane, rows[idx::len(cpus)], cpu, v) for idx, cpu in enumerate(cpus)]
                    measured = [item for future in runs for item in future.result()]
                after = sample(cpus)
                value = dict(round=rnd, variant=v, affinity=list(cpus), identities=hashes,
                    start=before, end=after, wall_s=time.monotonic() - start, rows=measured)
                receipt(f"{prefix}/{path.name}", value)
            if any(row["scaling_governor"] != "performance"
                   for label in ("start", "end") for row in value[label]["cpus"].values()):
                changed.append({"round": rnd, "variant": v})
            print(prefix, rnd, v, round(value["wall_s"], 3), flush=True)
            results[rnd, v] = value
    stats, pairs = summarize(results, variants, rows, rounds)
    report = dict(suite=suite, cpus=cpus, rounds=rounds, stats=stats, pairs=pairs, governor_affected=changed)
    receipt(f"{prefix}/summary.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=("chromium", "tizen30", "tizen177"))
    parser.add_argument("--cpus", type=int, nargs="+", required=True)
    parser.add_argument("--rounds", type=int, required=True)
    parser.add_argument("--variants", choices=list(compilers), nargs="+", required=True)
    args = parser.parse_args()
    run_bench(args.suite, args.cpus, args.rounds, args.variants)
