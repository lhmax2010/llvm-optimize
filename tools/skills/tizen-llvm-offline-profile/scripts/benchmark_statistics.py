#!/usr/bin/env python3
"""Analyze CPU-time measurements paired by round and translation unit."""
import argparse
from fractions import Fraction
from itertools import groupby
import json
import math
from pathlib import Path
import random
import statistics

from benchmark import quartiles, write_json

DEFAULT_PAIRS = (("V3", "V1"), ("V3", "V2"), ("V2", "V1"),
                 ("V1", "V0"), ("V2", "V0"), ("V3", "V0"))
GROUPS = (("all", None), ("small", "size_band"), ("medium", "size_band"), ("large", "size_band"),
          ("c", "language"), ("c++", "language"))
DRAWS = 10_000
SEED = 168


def wilcoxon(ratios):
    """Two-sided conditional sign randomization, with average tied ranks."""
    factors = sorted((max(x, 1/x), x > 1) for x in ratios if x != 1)
    n = len(factors)
    if not n:
        return {"nonzero_tus": n, "W": 0, "p": 1.0}
    width_bytes = (n + 8) // 8
    bit_width = 8 * width_bytes
    polynomial, cumulative, positive = 1, 0, 0
    for _, items in groupby(factors, key=lambda x: x[0]):
        tied = list(items)
        rank2 = 2*cumulative + len(tied) + 1
        for _, sign in tied:
            polynomial += polynomial << (rank2*bit_width)
            if sign:
                positive += rank2
        cumulative += len(tied)
    total = n*(n+1)
    tail = min(positive, total-positive)
    # Each coefficient has more bits than 2**n, so additions never carry
    # between coefficients of the polynomial.
    raw = polynomial.to_bytes((total+1)*width_bytes, "little")
    lower = sum(int.from_bytes(raw[i:i+width_bytes], "little")
                for i in range(0, (tail+1)*width_bytes, width_bytes))
    return {"nonzero_tus": n, "W": tail/2, "p": min(1.0, lower/(1 << (n-1)))}


def metrics(values):
    if not values:
        return {"tus": 0, "ratio": None, "ci": None, "p": None}
    logs = [math.log(float(x)) for x in values]
    count = len(logs)
    rng = random.Random(SEED)
    simulations = sorted(math.exp(sum(rng.choices(logs, k=count))/count) for _ in range(DRAWS))
    return {"tus": count, "ratio": math.exp(statistics.mean(logs)),
            "ci": [simulations[int(p*(DRAWS-1))] for p in (0.025, 0.975)], **wilcoxon(values)}


def summarize(rounds, inputs, pairs):
    variants = set(rounds[0]["variants"])
    order = [row["id"] for row in inputs]
    measurements = []
    for row in rounds:
        if set(row["variants"]) != variants:
            raise ValueError("Variant set differs between rounds")
        timed = {}
        for name, batch in row["variants"].items():
            if [item["tu"] for item in batch["measurements"]] != order:
                raise ValueError("Translation unit order differs from the input manifest")
            timed[name] = {item["tu"]:item for item in batch["measurements"]}
        measurements.append(timed)

    results = {}
    for numerator, denominator in pairs:
        by_tu = {}
        for entry in inputs:
            ident = entry["id"]
            values = []
            for timed in measurements:
                a, b = (timed[name][ident] for name in (numerator,denominator))
                if a["status"] == b["status"] == "PASS" and a["cpu_usec"]>0 and b["cpu_usec"]>0:
                    values.append(Fraction(a["cpu_usec"],b["cpu_usec"]))
            by_tu[ident] = {"median":statistics.median(values) if values else None,"round_pairs":len(values)}
        grouped = {}
        for label, key in GROUPS:
            selected = [by_tu[entry["id"]] for entry in inputs if key is None or entry[key]==label]
            grouped[label] = {**metrics([row["median"] for row in selected if row["median"] is not None]),
                              "available_tus":len(selected),"possible_round_pairs":len(selected)*len(rounds),
                              "valid_round_pairs":sum(row["round_pairs"] for row in selected)}
        results[numerator+"/"+denominator] = {
            "groups":grouped, "per_tu":{k:{"median":str(v["median"]) if v["median"] else None,
                                           "round_pairs":v["round_pairs"]} for k,v in by_tu.items()}}
    totals = {}
    max_rss = {}
    for name in sorted(variants):
        cpu, wall = [], []
        for row,timed in zip(rounds,measurements):
            if all(item["status"]=="PASS" for item in timed[name].values()):
                cpu.append(sum(item["cpu_usec"] for item in timed[name].values())/1e6)
                wall.append(row["variants"][name]["wall_seconds"])
        totals[name] = {"cpu_seconds":quartiles(cpu),"wall_seconds":quartiles(wall)}
        max_rss[name] = max(item["max_rss_bytes"] for timed in measurements for item in timed[name].values())
    return {"pairs":results,"totals":totals,"max_rss_bytes":max_rss,"rounds":len(rounds),
            "bootstrap_draws":DRAWS,"bootstrap_seed":SEED}


def render(results):
    lines = ["# Paired compiler benchmark", "",
             "| CPU-time ratio | Group | Measured / total units | Ratio | 95% CI | Wilcoxon p |",
             "|---|---|---:|---:|---:|---:|"]
    for pair,result in results["pairs"].items():
        for label, row in result["groups"].items():
            if row["ratio"] is None:
                ratio, ci, p = "-", "-", "-"
            else:
                ratio=f'{row["ratio"]:.4f}'
                ci=f'[{row["ci"][0]:.4f}, {row["ci"][1]:.4f}]'
                p=f'{row["p"]:.4g}'
            lines.append(f'| {pair} | {label} | {row["tus"]}/{row["available_tus"]} | {ratio} | {ci} | {p} |')
    lines.extend(["","| Variant | CPU median / IQR (s) | Wall median / IQR (s) | Maximum RSS (bytes) |",
                  "|---|---:|---:|---:|"])
    for name,stats in results["totals"].items():
        cpu,wall = stats["cpu_seconds"],stats["wall_seconds"]
        c = f'{cpu["median"]:.6f} / {cpu["iqr"]:.6f}' if cpu else "-"
        w = f'{wall["median"]:.6f} / {wall["iqr"]:.6f}' if wall else "-"
        lines.append(f'| {name} | {c} | {w} | {results["max_rss_bytes"][name]} |')
    return "\n".join(lines)+"\n"


def top_inputs(rounds, manifest, count):
    input_rows = manifest["inputs"]
    if not 0<count<=len(input_rows):
        raise ValueError("Subset count must fit the measured corpus")
    reference = manifest.get("baseline", "V0")
    medians = {}
    for entry in input_rows:
        ident=entry["id"]
        samples=[item["cpu_usec"] for row in rounds for item in row["variants"][reference]["measurements"]
                 if item["tu"]==ident and item["status"]=="PASS"]
        if len(samples)!=len(rounds):
            raise ValueError(f"Incomplete reference timing for {ident}")
        medians[ident]=statistics.median(samples)
    ranking=sorted(input_rows,key=lambda entry:(-medians[entry["id"]], entry["id"]))
    result={key:manifest[key] for key in ("tools","variants","training")}
    result["baseline"] = reference
    return {**result,"inputs":ranking[:count]}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run",required=True,type=Path)
    cli.add_argument("--output",required=True,type=Path)
    cli.add_argument("--pair",action="append",help="NUMERATOR/DENOMINATOR; repeat for multiple comparisons")
    cli.add_argument("--top-count",type=int,default=0)
    args=cli.parse_args()
    try:
        manifest=json.loads((args.run/"manifest.json").read_text())
        rounds=[json.loads(p.read_text()) for p in sorted(args.run.glob("round-*.json"))]
        rounds.sort(key=lambda r:r["round"])
        if [r["round"] for r in rounds]!=list(range(1,manifest["rounds"]+1)):
            raise ValueError("Formal rounds are missing or duplicated")
        names=set(manifest["variants"])
        pairs=[tuple(k.split("/")) for k in args.pair] if args.pair else [p for p in DEFAULT_PAIRS if set(p)<=names]
        if not pairs or any(len(p)!=2 or len(set(p))!=2 or not set(p)<=names for p in pairs):
            raise ValueError("Specify at least one valid distinct variant pair")
        qual=json.loads((args.run/"qualification.json").read_text())
        stats={**summarize(rounds,manifest["inputs"],pairs),**qual}
        stats["object_differences"]=[{"round":row["round"],**c} for row in rounds for c in row["comparisons"]
                                     if c["status"]!="IDENTICAL"]
        args.output.mkdir()
        write_json(args.output/"paired.json",stats)
        report=render(stats)
        status="PASS" if qual["object_identity_and_compiles_passed"] else "FAIL"
        report+=f"\nObject identity and compiler exits **{status}**.\n"
        if stats["object_differences"]:
            report+="\n"+"\n".join(
                f"- **{c['status']}** round {c['round']}, {c['variant']}, {c['tu']}"
                for c in stats["object_differences"])+"\n"
        (args.output/"paired.md").write_text(report)
        if args.top_count:
            write_json(args.output/"slow-inputs.json",top_inputs(rounds,manifest,args.top_count))
        return 0 if status=="PASS" else 1
    except (OSError,ValueError,KeyError) as error:
        cli.exit(2,f"{error}\n")


if __name__=="__main__":
    raise SystemExit(main())
