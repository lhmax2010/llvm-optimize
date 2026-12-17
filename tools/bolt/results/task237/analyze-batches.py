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

def estimate(values, seed):
    logs = [math.log(v) for v in values]
    n = len(logs)
    rng = random.Random(seed)
    draws = sorted(math.exp(statistics.mean(rng.choices(logs, k=n))) for _ in range(10000))
    return math.exp(statistics.mean(logs)), draws[249], draws[9749]

def by_component(mode, directory):
    data = {}
    for path in directory.glob('[0-9]*-*.json'):
        batch = json.loads(path.read_text())
        for row in batch['rows']:
            data[row['compiler'], row['round'], row['tu']] = row['cpu_s']
    required = range(5 if mode == 'single' else 10)
    rows = []
    for name in ('all', *dict.fromkeys(components.values())):
        ids = [i for i, section in components.items() if name in ('all', section)]
        for var in variants[1:]:
            matched = {}
            for i in ids:
                paired = [(data[var, round_no, i], data['G', round_no, i]) for round_no in required]
                matched[i] = statistics.median(b / a for b, a in paired)
            ratio, low, high = estimate(list(matched.values()), f'237-{mode}-{name}-{var}')
            totals = [sum(data[var, n, i] for i in ids) / sum(data['G', n, i] for i in ids) for n in required]
            rows.append([mode, name, var + '/G', len(ids), ratio, low, high, statistics.median(totals)])
    return rows

basis = report / 'chromium/G-T0-T1-T3'
with (report / 'chromium-components.tsv').open('w') as stream:
    writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
    writer.writerow(['mode', 'component', 'comparison', 'tu_count', 'tu_geomean_ratio',
                     'ci95_low', 'ci95_high', 'median_round_total_ratio'])
    for m in ('single', 'multi'):
        if (basis / m / 'summary.json').is_file():
            writer.writerows(by_component(m, basis / m))

warmup = json.loads((basis / 'single/-1-G.json').read_text())['rows']
with (report / 'chromium-g-warmup-ranking.tsv').open('w') as stream:
    writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
    writer.writerow(['tu', 'component', 'cpu_seconds', 'rss_kib'])
    for r in sorted(warmup, key=lambda x: x['cpu_s'], reverse=True):
        writer.writerow([r['tu'], components[r['tu']], r['cpu_s'], r['rss_kib']])
