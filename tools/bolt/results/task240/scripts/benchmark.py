"""Resume paired 168-style CPU benchmarks with per-batch environment receipts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import random
import statistics
import subprocess as sp
import time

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


def compile_one(tu, cpu, compiler, trace=None):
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
    obj.unlink()
    err.unlink()
    return dict(tu=tu["id"], cpu=cpu, cpu_s=usage.ru_utime + usage.ru_stime,
                user_s=usage.ru_utime, sys_s=usage.ru_stime, rss_kib=usage.ru_maxrss,
                wall_s=time.monotonic() - before)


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
    for rnd in range(-1, rounds):
        order = variants[rnd % len(variants):] + variants[:rnd % len(variants)]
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
