"""Gate the local control and summarize the trained compiler and time traces."""
import json
from datetime import datetime
from pathlib import Path
import statistics
import sys

from benchmark import SHARED_FROM, ZONE, admit_benchmark, compile_one, sample, scratch
from prepare import evidence, receipt, workspace


def result(suite, cores, order, ratio):
    path = evidence / f"{suite}-{cores}core-{order}/summary.json"
    return json.loads(path.read_text())["pairs"][ratio]


def l0_gate():
    ratios = {suite: result(suite, 1, "T3-L0", "L0/T3") for suite in ("chromium", "tizen30")}
    summary = {key: {k: v for k, v in ratio.items() if k != "per_tu_median"} for key, ratio in ratios.items()}
    ok = all(0.985 <= data["geomean"] <= 1.015 for data in ratios.values())
    receipt("L0-parity-gate.json", {"point_estimate_bounds": [0.985, 1.015], "status": "PASS" if ok else "FAIL", "ratios": summary})
    if not ok:
        raise ValueError(f"L0/T3 outside the requested bounds: {summary}")


def summarize():
    pairs = {
        "chromium-single-L3/G": result("chromium", 1, "G-L0-L3", "L3/G"),
        "chromium-dual-L3/G": result("chromium", 2, "G-L0-L3", "L3/G"),
        "chromium-single-L3/L0": result("chromium", 1, "G-L0-L3", "L3/L0"),
        "chromium-dual-L3/L0": result("chromium", 2, "G-L0-L3", "L3/L0"),
        "tizen30-L3/L0": result("tizen30", 1, "L0-L3", "L3/L0"),
        "tizen177-L3/L0": result("tizen177", 7, "L0-L3", "L3/L0"),
    }
    slim = {key: {k: v for k, v in ratio.items() if k != "per_tu_median"} for key, ratio in pairs.items()}
    regression = any(pairs[key]["geomean"] > 1.01 for key in ("tizen30-L3/L0", "tizen177-L3/L0"))
    receipt("E3-result.json", dict(ratios=slim, tizen_regression=regression,
             chromium_at_parity=all(pairs[key]["geomean"] <= 1.0 for key in pairs if key.endswith("L3/G")),
             close_candidate=not regression and all(pairs[key]["geomean"] <= 1.015 for key in pairs if key.endswith("L3/G"))))
    return slim


def trace():
    old = workspace / "archive/task237"
    ranking = old / "report/tools/bolt/results/task237/chromium-g-warmup-ranking.tsv"
    inputs = json.loads((old / "local/chromium-inputs.json").read_text())
    fastest_to_slowest = {}
    for line in ranking.read_text().splitlines()[1:]:
        for token in line.split("\t"):
            if token.startswith("blink-"):
                fastest_to_slowest[token] = line
    reference = next(tu for tu in inputs if tu["id"] == "blink-07")
    if reference["id"] not in fastest_to_slowest:
        raise ValueError("Cannot verify the longest recorded Blink TU")
    scratch.mkdir(exist_ok=True)
    calibration = admit_benchmark([1], "blink-trace") if datetime.now(ZONE) >= SHARED_FROM else None
    status = sample([1])
    data = {}
    for i in range(3):
        for name in (["G", "L0", "L3"] if i % 2 == 0 else ["L3", "L0", "G"]):
            path = scratch / f"trace-{name}-{i}.json"
            record = compile_one(reference, 1, name, path)
            events = json.loads(path.read_text())["traceEvents"]
            totals = {item["name"].removeprefix("Total "): item["dur"] / 1_000_000
                      for item in events if item.get("ph") == "X" and item["name"].startswith("Total ")}
            data.setdefault(name, []).append({"timing": record, "stages_s": totals, "environment": sample([1])})
    medians = {name: {stage: statistics.median(row["stages_s"][stage] for row in rows if stage in row["stages_s"])
                     for stage in sorted({stage for row in rows for stage in row["stages_s"]})}
               for name, rows in data.items()}
    receipt("blink-time-trace.json", {"tu": reference["id"], "initial_environment": status,
            "medians_s": medians, "rounds": data, "calibration": calibration,
            "task237": "../../task237/chromium-time-trace.json"})


if __name__ == "__main__":
    actions = {"l0": l0_gate, "summary": summarize, "trace": trace}
    actions[sys.argv[1]]()
