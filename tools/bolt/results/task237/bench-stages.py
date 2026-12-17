"""Run serial benchmark stages; each measure.py batch is resumable."""
from pathlib import Path
import json
import subprocess
import sys
import time

root = Path.cwd()
out = root.parent / 'report/tools/bolt/results/task237'
steps = out / 'benchmark-stages.jsonl'

def step(label, *argv):
    start = time.time()
    result = subprocess.run([sys.executable, '-u', *argv])
    elapsed = time.time() - start
    with steps.open('a') as stream:
        stream.write(json.dumps(dict(stage=label, started=start, wall_s=elapsed,
                                     status=result.returncode, argv=list(argv))) + '\n')
    if result.returncode:
        print('Stage failed', label, result.returncode, flush=True)
    return result.returncode == 0

def lanes(suite):
    path = out / suite / 'G-T0-T1-T3/single'
    samples = {}
    for file in path.glob('[0-9]*.json'):
        for row in json.loads(file.read_text())['rows']:
            samples[row['tu']] = max(samples.get(row['tu'], 0), row['rss_kib'])
    worst = sorted(samples.values(), reverse=True)
    # Include margin for the benchmark driver, loader and OS-charged input.
    count = max((n for n in range(2, 5) if sum(worst[:n]) < 5 * 1024 * 1024), default=2)
    print('multi lane admission', suite, count, worst[:4], flush=True)
    return [str(x) for x in range(1, count + 1)]

suite = sys.argv[1]
if not step('primary single', 'measure.py', suite, '--modes', 'single'):
    sys.exit(1)
cpus = lanes(suite)
if not step('primary multi', 'measure.py', suite, '--modes', 'multi', '--multi-cpus', *cpus):
    sys.exit(1)
step('compiler phase traces', 'traces.py', suite)
step('Tizen control single and multi', 'measure.py', 'tizen', '--multi-cpus', *cpus)
if step('allocator primary single', 'measure.py', suite, '--modes', 'single', '--variants', 'T3', 'T3M'):
    stat = out / suite / 'T3-T3M/single/summary.json'
    ratio = json.loads(stat.read_text())['T3M']['vs_T3']
    if ratio['ci95'][1] < 1.0:
        step('allocator Tizen control', 'measure.py', 'tizen', '--variants', 'T3', 'T3M', '--multi-cpus', *cpus)
    else:
        print('Allocator Tizen control deferred: primary confidence interval includes breakeven or regression.', flush=True)
