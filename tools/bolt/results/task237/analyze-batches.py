"""Summarize completed Chromium batches by component and workload weight."""
import csv
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path

root = Path.cwd()
report = root.parent / 'report/tools/bolt/results/task237'
inputs = json.loads((root / 'chromium-inputs.json').read_text())
components = {x['id']: x['component'] for x in inputs}
variants = ('G', 'T0', 'T1', 'T3')
basis = report / 'chromium/G-T0-T1-T3'
warmup = json.loads((basis / 'single/-1-G.json').read_text())['rows']
rank = [x['tu'] for x in sorted(warmup, key=lambda r: r['cpu_s'])]
groups = {'all': list(components)}
for name in dict.fromkeys(components.values()):
    groups[name] = [i for i, section in components.items() if section == name]
groups['fastest-10'] = rank[:10]
groups['middle-20'] = rank[10:30]
groups['slowest-10'] = rank[30:]

def estimate(values, seed):
    logs = [math.log(v) for v in values]
    n = len(logs)
    rng = random.Random(seed)
    draws = sorted(math.exp(statistics.mean(rng.choices(logs, k=n))) for _ in range(10000))
    return math.exp(statistics.mean(logs)), draws[249], draws[9749]

def by_component(mode, directory):
    data = {}
    aggregate = json.loads((directory/"summary.json").read_text())
    for path in directory.glob('[0-9]*-*.json'):
        batch = json.loads(path.read_text())
        for row in batch['rows']:
            data[row['compiler'], row['round'], row['tu']] = row['cpu_s']
    required = range(5 if mode == 'single' else 10)
    rows = []
    for name, ids in groups.items():
        comparisons = [(v, "G") for v in variants[1:]] + [("T3", "T1")]
        for var, ref in comparisons:
            matched = {}
            for i in ids:
                paired = [(data[var, round_no, i], data[ref, round_no, i]) for round_no in required]
                matched[i] = statistics.median(b / a for b, a in paired)
            if name == "all":
                full = aggregate[var]["vs_" + ref]
                ratio, (low, high) = full["geomean"], full["ci95"]
            else:
                ratio, low, high = estimate(list(matched.values()), f'237-{mode}-{name}-{var}-{ref}')
            totals = [sum(data[var, n, i] for i in ids) / sum(data[ref, n, i] for i in ids) for n in required]
            rows.append([mode, name, var + '/' + ref, len(ids), ratio, low, high, statistics.median(totals)])
    return rows

with (report / 'chromium-components.tsv').open('w') as stream:
    writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
    writer.writerow(['mode', 'component', 'comparison', 'tu_count', 'tu_geomean_ratio',
                     'ci95_low', 'ci95_high', 'median_round_total_ratio'])
    for m in ('single', 'multi'):
        if (basis / m / 'summary.json').is_file():
            writer.writerows(by_component(m, basis / m))

with (report / 'chromium-g-warmup-ranking.tsv').open('w') as stream:
    writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
    writer.writerow(['tu', 'component', 'cpu_seconds', 'rss_kib'])
    for r in sorted(warmup, key=lambda x: x['cpu_s'], reverse=True):
        writer.writerow([r['tu'], components[r['tu']], r['cpu_s'], r['rss_kib']])
